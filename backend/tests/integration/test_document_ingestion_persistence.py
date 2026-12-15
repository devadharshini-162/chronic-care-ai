import os

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.guidelines.seed import seed_guideline_sources
from app.persistence.database import get_engine
from app.persistence.models.retrieval import GuidelineChunkRecord
from app.services.retrieval.ingestion import (
    chunk_page_text,
    persist_ingested_chunks,
    run_ingestion_pipeline,
)


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL ingestion persistence tests.",
)
def test_persist_ingested_chunks_round_trip() -> None:
    engine = get_engine()
    page_text = "We recommend initiating an SGLT2i in patients with T2DM and CKD."
    chunks = chunk_page_text(
        guideline_id="G01",
        version_year=2024,
        pdf_page=45,
        section="Chapter 3",
        page_text=page_text,
    )
    with Session(engine) as session:
        seed_guideline_sources(session)
        inserted = persist_ingested_chunks(session, chunks)
        assert inserted == len(chunks)
        # Idempotent re-run inserts 0
        assert persist_ingested_chunks(session, chunks) == 0

        loaded = session.scalars(
            select(GuidelineChunkRecord).where(GuidelineChunkRecord.chunk_id == chunks[0].chunk_id)
        ).first()
        assert loaded is not None
        assert loaded.guideline_id == "G01"
        assert loaded.version_year == 2024
        assert loaded.pdf_page == 45
        assert loaded.section == "Chapter 3"
        assert page_text[loaded.char_start : loaded.char_end] == loaded.original_text

        session.delete(loaded)
        session.commit()


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL ingestion persistence tests.",
)
def test_run_ingestion_pipeline_end_to_end(tmp_path) -> None:
    import json

    pdf_g01 = tmp_path / "G01.pdf"
    pdf_g02 = tmp_path / "G02.pdf"
    pdf_g01.write_bytes(b"%PDF-1.4")
    pdf_g02.write_bytes(b"%PDF-1.4")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "sources": [
                    {
                        "guideline_id": "G01",
                        "version_year": 2024,
                        "file_path": "G01.pdf",
                        "page_count": 1,
                        "permitted_use": "RESEARCH_NON_COMMERCIAL",
                    },
                    {
                        "guideline_id": "G02",
                        "version_year": 2026,
                        "file_path": "G02.pdf",
                        "page_count": 5,
                        "permitted_use": "NOT_CLEARED_FOR_TEXT_MINING_ML",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    engine = get_engine()
    with Session(engine) as session:
        seed_guideline_sources(session)
        report = run_ingestion_pipeline(
            session,
            manifest,
            tmp_path,
            page_extractor=lambda _p, _n: {1: "End-to-end SGLT2i recommendation text."},
        )
        assert report.total_chunks == 1
        assert report.processed_sources == ["G01"]
        assert report.excluded_sources == ["G02"]

        row = session.scalars(
            select(GuidelineChunkRecord).where(
                GuidelineChunkRecord.original_text == "End-to-end SGLT2i recommendation text."
            )
        ).first()
        assert row is not None
        assert row.section is None
        session.delete(row)
        session.commit()
