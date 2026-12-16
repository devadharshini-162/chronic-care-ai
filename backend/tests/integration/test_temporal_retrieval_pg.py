import os
from datetime import datetime, timezone

import pytest
from sqlalchemy.orm import Session

from app.domain.guidelines.seed import seed_guideline_sources
from app.persistence.database import get_engine
from app.persistence.models.guideline import GuidelineSource
from app.services.retrieval.temporal import as_of_hybrid_search


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL temporal retrieval tests.",
)
def test_as_of_retrieval_prevents_future_guideline_version() -> None:
    """Artificial version-boundary test: at 2023-06-01, G01 (2024-04-01) must be excluded."""
    engine = get_engine()
    with Session(engine) as session:
        seed_guideline_sources(session)

        # Before G01 (2024-04-01) was published -> G01 must return []
        early_hits = as_of_hybrid_search(
            session,
            query_text="SGLT2i CKD",
            assessed_as_of=datetime(2023, 6, 1, tzinfo=timezone.utc),
            guideline_id="G01",
            explicit_version_year=2024,
        )
        assert early_hits == []

        # At 2023-06-01, G04 (2022-11-01) IS eligible
        g04_hits = as_of_hybrid_search(
            session,
            query_text="SGLT2i CKD",
            assessed_as_of=datetime(2023, 6, 1, tzinfo=timezone.utc),
            guideline_id="G04",
        )
        assert len(g04_hits) >= 1
        assert all(h.hit.guideline_id == "G04" for h in g04_hits)
        assert all("<= assessment date 2023-06-01" in h.eligibility_reason for h in g04_hits)

        # After G01 (2024-04-01) -> G01 IS eligible
        later_hits = as_of_hybrid_search(
            session,
            query_text="SGLT2i CKD",
            assessed_as_of=datetime(2025, 1, 1, tzinfo=timezone.utc),
            guideline_id="G01",
        )
        assert len(later_hits) >= 1
        assert all(h.hit.guideline_id == "G01" for h in later_hits)

        # All 5 GuidelineSource records have publication_date; unknown publication_date must be excluded
        g01 = session.get(GuidelineSource, "G01")
        assert g01 is not None and g01.publication_date is not None
        orig_pub = g01.publication_date
        g01.publication_date = None
        session.flush()
        try:
            null_pub_hits = as_of_hybrid_search(
                session,
                query_text="SGLT2i CKD",
                assessed_as_of=datetime(2025, 1, 1, tzinfo=timezone.utc),
                guideline_id="G01",
            )
            assert null_pub_hits == []
        finally:
            g01.publication_date = orig_pub
            session.rollback()
