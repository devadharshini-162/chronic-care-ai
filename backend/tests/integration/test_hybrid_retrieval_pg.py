import os

import pytest
from sqlalchemy.orm import Session

from app.domain.guidelines.seed import seed_guideline_sources
from app.persistence.database import get_engine
from app.persistence.models.retrieval import GuidelineChunkRecord
from app.services.retrieval.hybrid import hybrid_search


def _unit_vec(index: int, dim: int = 384) -> list[float]:
    v = [0.0] * dim
    v[index] = 1.0
    return v


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL hybrid retrieval tests.",
)
def test_hybrid_search_strict_version_filter_no_cross_version_leakage() -> None:
    engine = get_engine()
    c1_id = "chunk-g01-2024-sglt2i"
    c2_id = "chunk-g04-2022-sglt2i"

    with Session(engine) as session:
        seed_guideline_sources(session)
        for cid in (c1_id, c2_id):
            existing = session.query(GuidelineChunkRecord).filter_by(chunk_id=cid).first()
            if existing:
                session.delete(existing)
        session.flush()

        r1 = GuidelineChunkRecord(
            chunk_id=c1_id,
            guideline_id="G01",
            version_year=2024,
            pdf_page=45,
            section="Ch 3",
            char_start=0,
            char_end=40,
            original_text="Initiate SGLT2i in CKD when eGFR >= 20.",
            normalized_text="initiate sglt2i in ckd when egfr >= 20.",
            span_checksum="a" * 64,
            embedding=_unit_vec(0),
        )
        r2 = GuidelineChunkRecord(
            chunk_id=c2_id,
            guideline_id="G04",
            version_year=2022,
            pdf_page=12,
            section="Ch 1",
            char_start=0,
            char_end=45,
            original_text="Initiate SGLT2i in diabetes and CKD.",
            normalized_text="initiate sglt2i in diabetes and ckd.",
            span_checksum="b" * 64,
            embedding=_unit_vec(0),
        )
        session.add_all([r1, r2])
        session.commit()

        # Filter strictly to G01 / 2024 -> must never return G04 / 2022
        hits = hybrid_search(
            session,
            query_text="SGLT2i CKD",
            query_embedding=_unit_vec(0),
            guideline_id="G01",
            version_year=2024,
            top_k=5,
        )
        assert 1 <= len(hits) <= 5
        assert all(h.guideline_id == "G01" and h.version_year == 2024 for h in hits)

        session.delete(r1)
        session.delete(r2)
        session.commit()
