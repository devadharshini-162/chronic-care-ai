from datetime import date, datetime

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models.guideline import GuidelineSource
from app.services.retrieval.hybrid import DEFAULT_TOP_K, RetrievalHit, hybrid_search


class TemporalRetrievalHit(BaseModel):
    hit: RetrievalHit
    publication_date: date | None
    eligibility_reason: str


def as_of_hybrid_search(
    db: Session,
    query_text: str,
    assessed_as_of: datetime,
    *,
    query_embedding: list[float] | None = None,
    guideline_id: str | None = None,
    explicit_version_year: int | None = None,
    top_k: int = DEFAULT_TOP_K,
) -> list[TemporalRetrievalHit]:
    """Retrieve guideline chunks eligible as-of assessed_as_of, preventing future-version leakage."""
    as_of_date = assessed_as_of.date()
    stmt = select(GuidelineSource)
    if guideline_id is not None:
        stmt = stmt.where(GuidelineSource.guideline_id == guideline_id)
    if explicit_version_year is not None:
        stmt = stmt.where(GuidelineSource.version_year == explicit_version_year)

    sources = list(db.scalars(stmt).all())
    eligible_sources = [
        s for s in sources
        if s.publication_date is not None and s.publication_date <= as_of_date
    ]
    if not eligible_sources:
        return []

    results: list[TemporalRetrievalHit] = []
    for src in eligible_sources:
        hits = hybrid_search(
            db,
            query_text=query_text,
            query_embedding=query_embedding,
            guideline_id=src.guideline_id,
            version_year=src.version_year,
            top_k=top_k,
        )
        reason = (
            f"Eligible: {src.guideline_id} ({src.version_year}) published "
            f"{src.publication_date.isoformat() if src.publication_date else 'unknown'} "
            f"<= assessment date {as_of_date.isoformat()}."
        )
        for h in hits:
            results.append(
                TemporalRetrievalHit(
                    hit=h,
                    publication_date=src.publication_date,
                    eligibility_reason=reason,
                )
            )

    results.sort(key=lambda item: (-item.hit.rrf_score, item.hit.chunk_id))
    return results[:top_k]
