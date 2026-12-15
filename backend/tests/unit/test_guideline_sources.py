from datetime import datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.domain.guidelines.schemas import (
    FROZEN_GUIDELINE_CORPUS,
    ArchiveStatus,
    FrozenGuidelineId,
    GuidelineSourceCreate,
    compute_sha256,
    verify_file_checksum,
)


def test_frozen_corpus_contains_exact_five_documents() -> None:
    assert set(FROZEN_GUIDELINE_CORPUS.keys()) == {
        FrozenGuidelineId.G01,
        FrozenGuidelineId.G02,
        FrozenGuidelineId.G03,
        FrozenGuidelineId.G04,
        FrozenGuidelineId.G05,
    }


def test_archived_source_requires_checksum_and_file_path() -> None:
    with pytest.raises(ValidationError):
        GuidelineSourceCreate(
            guideline_id=FrozenGuidelineId.G01,
            official_title="KDIGO CKD 2024",
            issuing_body="KDIGO",
            version_year=2024,
            source_url="https://kdigo.org/guidelines/ckd-evaluation-and-management/",
            archive_status=ArchiveStatus.ARCHIVED,
        )

    with pytest.raises(ValidationError):
        GuidelineSourceCreate(
            guideline_id=FrozenGuidelineId.G01,
            official_title="KDIGO CKD 2024",
            issuing_body="KDIGO",
            version_year=2024,
            source_url="https://kdigo.org/guidelines/ckd-evaluation-and-management/",
            archive_status=ArchiveStatus.ARCHIVED,
            file_path="docs/guidelines/G01.pdf",
            sha256_checksum="not-a-valid-sha256",
            retrieved_at=datetime.now(timezone.utc),
        )


def test_checksum_computation_and_verification(tmp_path: Path) -> None:
    sample = tmp_path / "G01.pdf"
    sample.write_bytes(b"KDIGO 2024 CKD Guideline")
    digest = compute_sha256(sample)
    assert len(digest) == 64
    assert verify_file_checksum(sample, digest) is True
    assert verify_file_checksum(sample, "0" * 64) is False
