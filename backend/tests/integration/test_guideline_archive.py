import json
import os
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.guidelines.schemas import GuidelineSourceCreate, verify_file_checksum
from app.domain.guidelines.seed import DEFAULT_MANIFEST_PATH, seed_guideline_sources
from app.persistence.database import get_engine
from app.persistence.models.guideline import GuidelineSource

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_manifest_completeness_and_archived_checksums() -> None:
    payload = json.loads(DEFAULT_MANIFEST_PATH.read_text(encoding="utf-8"))
    sources = payload["sources"]
    assert len(sources) == 5

    by_id = {s["guideline_id"]: s for s in sources}
    assert set(by_id.keys()) == {"G01", "G02", "G03", "G04", "G05"}

    # G02 must be explicitly flagged as NOT CLEARED FOR TEXT MINING/ML
    assert by_id["G02"]["permitted_use"] == "NOT_CLEARED_FOR_TEXT_MINING_ML"
    assert "NOT CLEARED FOR TEXT MINING/ML" in by_id["G02"]["licensing_notes"]

    # G03 must record parallel publication and both correction notices
    assert len(by_id["G03"]["parallel_publications"]) >= 1
    assert len(by_id["G03"]["correction_notices"]) == 2

    # Validate schema and verify actual archived PDFs on disk
    for item in sources:
        validated = GuidelineSourceCreate(**item)
        pdf_path = REPO_ROOT / validated.file_path
        assert pdf_path.exists(), f"Missing archived PDF: {pdf_path}"
        assert verify_file_checksum(pdf_path, validated.sha256_checksum) is True


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL integration tests.",
)
def test_idempotent_guideline_seeding() -> None:
    engine = get_engine()
    with Session(engine) as session:
        count1 = seed_guideline_sources(session)
        count2 = seed_guideline_sources(session)
        assert count1 == 5
        assert count2 == 5

        rows = session.scalars(select(GuidelineSource)).all()
        assert {r.guideline_id for r in rows} == {"G01", "G02", "G03", "G04", "G05"}
