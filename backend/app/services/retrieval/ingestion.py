import hashlib
import json
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel, Field


class GuidelineChunk(BaseModel):
    chunk_id: str
    guideline_id: str
    version_year: int
    pdf_page: int
    section: str | None = None
    char_start: int
    char_end: int
    original_text: str
    normalized_text: str
    span_checksum: str


class IngestionValidationReport(BaseModel):
    total_chunks: int
    per_source_status: dict[str, str] = Field(default_factory=dict)
    processed_sources: list[str] = Field(default_factory=list)
    excluded_sources: list[str] = Field(default_factory=list)
    missing_pages: list[dict[str, object]] = Field(default_factory=list)
    duplicate_spans: list[str] = Field(default_factory=list)
    extraction_errors: list[str] = Field(default_factory=list)


def normalize_retrieval_text(text: str) -> str:
    """Normalize text for retrieval without altering original_text."""
    return re.sub(r"\s+", " ", text).strip().lower()


def chunk_page_text(
    guideline_id: str,
    version_year: int,
    pdf_page: int,
    section: str | None,
    page_text: str,
    chunk_size: int = 800,
    overlap: int = 100,
) -> list[GuidelineChunk]:
    """Split page_text into citation-safe chunks with exact reconstructable offsets."""
    if not page_text.strip():
        return []
    chunks: list[GuidelineChunk] = []
    step = max(1, chunk_size - overlap)
    start = 0
    n = len(page_text)
    while start < n:
        end = min(n, start + chunk_size)
        original = page_text[start:end]
        if original.strip():
            span_key = f"{guideline_id}:{version_year}:{pdf_page}:{start}:{end}"
            chunk_id = hashlib.sha256(span_key.encode("utf-8")).hexdigest()[:24]
            span_checksum = hashlib.sha256(original.encode("utf-8")).hexdigest()
            chunks.append(
                GuidelineChunk(
                    chunk_id=chunk_id,
                    guideline_id=guideline_id,
                    version_year=version_year,
                    pdf_page=pdf_page,
                    section=section,
                    char_start=start,
                    char_end=end,
                    original_text=original,
                    normalized_text=normalize_retrieval_text(original),
                    span_checksum=span_checksum,
                )
            )
        if end >= n:
            break
        start += step
    return chunks


def extract_pdf_pages_pdftotext(pdf_path: Path, page_count: int) -> dict[int, str]:
    """Extract text per physical page using pdftotext."""
    pages: dict[int, str] = {}
    for page_num in range(1, page_count + 1):
        res = subprocess.run(
            ["pdftotext", "-f", str(page_num), "-l", str(page_num), str(pdf_path), "-"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            pages[page_num] = res.stdout
    return pages


def ingest_from_manifest(
    manifest_path: Path,
    repo_root: Path,
    page_extractor: Callable[[Path, int], dict[int, str]] = extract_pdf_pages_pdftotext,
    chunk_size: int = 800,
    overlap: int = 100,
) -> tuple[list[GuidelineChunk], IngestionValidationReport]:
    """Ingest cleared guideline PDFs from manifest, excluding G02 until written permission."""
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    all_chunks: list[GuidelineChunk] = []
    seen_span_checksums: set[str] = set()
    report = IngestionValidationReport(total_chunks=0)

    for src in payload["sources"]:
        gid = src["guideline_id"]
        if src.get("permitted_use") == "NOT_CLEARED_FOR_TEXT_MINING_ML":
            report.excluded_sources.append(gid)
            report.per_source_status[gid] = "EXCLUDED_BY_LICENSING"
            continue

        pdf_path = repo_root / src["file_path"]
        if not pdf_path.exists():
            report.extraction_errors.append(f"{gid}: Missing file {pdf_path}")
            report.per_source_status[gid] = "MISSING_FILE"
            continue

        page_count = src.get("page_count") or 0
        try:
            pages = page_extractor(pdf_path, page_count)
        except Exception as exc:  # pragma: no cover
            report.extraction_errors.append(f"{gid}: {exc}")
            report.per_source_status[gid] = "EXTRACTION_ERROR"
            continue

        report.processed_sources.append(gid)
        report.per_source_status[gid] = "PROCESSED"
        for page_num in range(1, page_count + 1):
            text = pages.get(page_num, "")
            if not text.strip():
                report.missing_pages.append({"guideline_id": gid, "pdf_page": page_num})
                continue
            page_chunks = chunk_page_text(
                guideline_id=gid,
                version_year=src["version_year"],
                pdf_page=page_num,
                section=None,
                page_text=text,
                chunk_size=chunk_size,
                overlap=overlap,
            )
            for ch in page_chunks:
                if ch.span_checksum in seen_span_checksums:
                    report.duplicate_spans.append(ch.chunk_id)
                else:
                    seen_span_checksums.add(ch.span_checksum)
                all_chunks.append(ch)

    report.total_chunks = len(all_chunks)
    return all_chunks, report


def persist_ingested_chunks(db, chunks: list[GuidelineChunk]) -> int:
    """Idempotently persist GuidelineChunk records to PostgreSQL."""
    from sqlalchemy import select
    from app.persistence.models.retrieval import GuidelineChunkRecord

    inserted = 0
    for ch in chunks:
        existing = db.scalars(
            select(GuidelineChunkRecord).where(GuidelineChunkRecord.chunk_id == ch.chunk_id)
        ).first()
        if existing is not None:
            continue
        db.add(
            GuidelineChunkRecord(
                chunk_id=ch.chunk_id,
                guideline_id=ch.guideline_id,
                version_year=ch.version_year,
                pdf_page=ch.pdf_page,
                section=ch.section,
                char_start=ch.char_start,
                char_end=ch.char_end,
                original_text=ch.original_text,
                normalized_text=ch.normalized_text,
                span_checksum=ch.span_checksum,
            )
        )
        inserted += 1
    db.commit()
    return inserted


def run_ingestion_pipeline(
    db,
    manifest_path: Path,
    repo_root: Path,
    page_extractor: Callable[[Path, int], dict[int, str]] = extract_pdf_pages_pdftotext,
    chunk_size: int = 800,
    overlap: int = 100,
) -> IngestionValidationReport:
    """End-to-end S06-T01 entry point: extract/chunk -> persist -> return validation report."""
    chunks, report = ingest_from_manifest(
        manifest_path=manifest_path,
        repo_root=repo_root,
        page_extractor=page_extractor,
        chunk_size=chunk_size,
        overlap=overlap,
    )
    persist_ingested_chunks(db, chunks)
    return report
