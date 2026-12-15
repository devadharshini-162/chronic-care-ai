import os

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.persistence.database import get_engine
from app.persistence.models.guideline import GuidelineSource


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL integration tests.",
)
def test_guideline_source_persistence_and_frozen_id_constraint() -> None:
    engine = get_engine()
    with Session(engine) as session:
        existing = session.get(GuidelineSource, "G01")
        if existing is not None:
            session.delete(existing)
            session.commit()

        src = GuidelineSource(
            guideline_id="G01",
            official_title="KDIGO CKD Guideline",
            issuing_body="KDIGO",
            version_year=2024,
            source_url="https://kdigo.org/",
            archive_status="PENDING_ARCHIVE",
            section_page_map={"Chapter 1": "p. 1-20"},
        )
        session.add(src)
        session.commit()

        # Non-frozen guideline_id must fail check constraint
        bad_src = GuidelineSource(
            guideline_id="G99",
            official_title="Unofficial Guideline",
            issuing_body="Other",
            version_year=2026,
            source_url="https://example.com/",
            archive_status="PENDING_ARCHIVE",
            section_page_map={},
        )
        session.add(bad_src)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        session.delete(src)
        session.commit()
