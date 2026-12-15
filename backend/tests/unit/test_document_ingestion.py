import json
from pathlib import Path

from app.services.retrieval.ingestion import (
    chunk_page_text,
    ingest_from_manifest,
)


def test_source_span_reconstruction_and_separate_normalized_text() -> None:
    page_text = "We recommend initiating an SGLT2i   in patients with T2DM and CKD when eGFR >= 20 mL/min/1.73 m2."
    chunks = chunk_page_text(
        guideline_id="G01",
        version_year=2024,
        pdf_page=45,
        section="Chapter 3",
        page_text=page_text,
        chunk_size=50,
        overlap=10,
    )
    assert len(chunks) >= 2
    for c in chunks:
        assert page_text[c.char_start : c.char_end] == c.original_text
        assert c.normalized_text != c.original_text
        assert "  " not in c.normalized_text


def test_g02_excluded_and_validation_report_tracks_missing_and_duplicates(tmp_path: Path) -> None:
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
                        "page_count": 3,
                        "permitted_use": "RESEARCH_NON_COMMERCIAL",
                    },
                    {
                        "guideline_id": "G02",
                        "version_year": 2026,
                        "file_path": "G02.pdf",
                        "page_count": 10,
                        "permitted_use": "NOT_CLEARED_FOR_TEXT_MINING_ML",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    called_paths: list[Path] = []

    def fake_extractor(path: Path, page_count: int) -> dict[int, str]:
        called_paths.append(path)
        return {
            1: "Identical span text.",
            2: "",  # missing/blank page
            3: "Identical span text.",  # duplicate span
        }

    chunks, report = ingest_from_manifest(manifest, tmp_path, page_extractor=fake_extractor)
    assert pdf_g02 not in called_paths
    assert report.excluded_sources == ["G02"]
    assert report.processed_sources == ["G01"]
    assert report.per_source_status == {"G01": "PROCESSED", "G02": "EXCLUDED_BY_LICENSING"}
    assert report.missing_pages == [{"guideline_id": "G01", "pdf_page": 2}]
    assert len(report.duplicate_spans) == 1
    assert len(chunks) == 2
    assert all(c.section is None for c in chunks)
    assert json.loads(report.model_dump_json())["total_chunks"] == 2
