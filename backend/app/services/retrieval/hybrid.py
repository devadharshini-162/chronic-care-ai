import re
from collections import defaultdict

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.persistence.models.retrieval import GuidelineChunkRecord

DEFAULT_TOP_K = 5
RRF_K = 60


class RetrievalHit(BaseModel):
    chunk_id: str
    guideline_id: str
    version_year: int
    pdf_page: int
    section: str | None
    original_text: str
    rrf_score: float


def reciprocal_rank_fusion(
    fts_ranked_ids: list[str],
    vec_ranked_ids: list[str],
    *,
    k: int = RRF_K,
    top_k: int = DEFAULT_TOP_K,
) -> list[tuple[str, float]]:
    """Fuse FTS and vector rankings using Reciprocal Rank Fusion (RRF)."""
    scores: dict[str, float] = defaultdict(float)
    for rank, cid in enumerate(fts_ranked_ids, start=1):
        scores[cid] += 1.0 / (k + rank)
    for rank, cid in enumerate(vec_ranked_ids, start=1):
        scores[cid] += 1.0 / (k + rank)

    # Deterministic sort: highest RRF score first, then chunk_id ascending
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return ordered[:top_k]


def hybrid_search(
    db: Session,
    query_text: str,
    query_embedding: list[float] | None = None,
    *,
    guideline_id: str | None = None,
    version_year: int | None = None,
    top_k: int = DEFAULT_TOP_K,
    candidate_limit: int = 25,
) -> list[RetrievalHit]:
    """Run version-filtered PostgreSQL FTS + pgvector search fused with RRF."""
    base_filters = []
    if guideline_id is not None:
        base_filters.append(GuidelineChunkRecord.guideline_id == guideline_id)
    if version_year is not None:
        base_filters.append(GuidelineChunkRecord.version_year == version_year)

    ts_vector = func.to_tsvector("english", GuidelineChunkRecord.normalized_text)
    tokens = re.findall(r"[a-zA-Z0-9]+", query_text)
    if tokens:
        or_query = " | ".join(tokens)
        ts_query = func.to_tsquery("english", or_query)
    else:
        ts_query = func.websearch_to_tsquery("english", query_text)
    fts_stmt = (
        select(GuidelineChunkRecord.chunk_id)
        .where(*base_filters, ts_vector.op("@@")(ts_query))
        .order_by(func.ts_rank_cd(ts_vector, ts_query).desc())
        .limit(candidate_limit)
    )
    fts_ids = list(db.scalars(fts_stmt).all())

    vec_ids: list[str] = []
    if query_embedding is not None:
        vec_stmt = (
            select(GuidelineChunkRecord.chunk_id)
            .where(*base_filters, GuidelineChunkRecord.embedding.is_not(None))
            .order_by(GuidelineChunkRecord.embedding.cosine_distance(query_embedding))
            .limit(candidate_limit)
        )
        vec_ids = list(db.scalars(vec_stmt).all())

    fused = reciprocal_rank_fusion(fts_ids, vec_ids, top_k=top_k)
    if not fused:
        return []

    score_map = dict(fused)
    rows = list(
        db.scalars(
            select(GuidelineChunkRecord).where(
                GuidelineChunkRecord.chunk_id.in_(list(score_map.keys()))
            )
        ).all()
    )
    row_by_id = {r.chunk_id: r for r in rows}

    hits: list[RetrievalHit] = []
    for cid, score in fused:
        r = row_by_id.get(cid)
        if r is not None:
            hits.append(
                RetrievalHit(
                    chunk_id=r.chunk_id,
                    guideline_id=r.guideline_id,
                    version_year=r.version_year,
                    pdf_page=r.pdf_page,
                    section=r.section,
                    original_text=r.original_text,
                    rrf_score=score,
                )
            )
    return hits
