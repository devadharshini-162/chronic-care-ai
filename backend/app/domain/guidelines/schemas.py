import hashlib
import re
from datetime import date, datetime
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FrozenGuidelineId(str, Enum):
    G01 = "G01"
    G02 = "G02"
    G03 = "G03"
    G04 = "G04"
    G05 = "G05"


class ArchiveStatus(str, Enum):
    ARCHIVED = "ARCHIVED"
    PENDING_ARCHIVE = "PENDING_ARCHIVE"


FROZEN_GUIDELINE_CORPUS: dict[FrozenGuidelineId, dict[str, object]] = {
    FrozenGuidelineId.G01: {
        "official_title": "KDIGO Clinical Practice Guideline for the Evaluation and Management of Chronic Kidney Disease",
        "issuing_body": "KDIGO",
        "version_year": 2024,
    },
    FrozenGuidelineId.G02: {
        "official_title": "ADA Standards of Care in Diabetes",
        "issuing_body": "ADA",
        "version_year": 2026,
    },
    FrozenGuidelineId.G03: {
        "official_title": "AHA/ACC High Blood Pressure Guideline",
        "issuing_body": "AHA/ACC",
        "version_year": 2025,
    },
    FrozenGuidelineId.G04: {
        "official_title": "KDIGO Clinical Practice Guideline for Diabetes Management in Chronic Kidney Disease",
        "issuing_body": "KDIGO",
        "version_year": 2022,
    },
    FrozenGuidelineId.G05: {
        "official_title": "ADA–KDIGO Diabetes Management in Chronic Kidney Disease Consensus Report",
        "issuing_body": "ADA/KDIGO",
        "version_year": 2022,
    },
}


class GuidelineSourceCreate(BaseModel):
    guideline_id: FrozenGuidelineId
    official_title: str = Field(..., min_length=1, max_length=256)
    issuing_body: str = Field(..., min_length=1, max_length=128)
    version_year: int = Field(..., ge=2000, le=2100)
    publication_date: date | None = None
    source_url: str = Field(..., min_length=1, max_length=512)
    retrieved_at: datetime | None = None
    file_path: str | None = Field(default=None, max_length=512)
    sha256_checksum: str | None = Field(default=None, max_length=64)
    page_count: int | None = Field(default=None, ge=1)
    archive_status: ArchiveStatus = ArchiveStatus.PENDING_ARCHIVE
    licensing_notes: str = Field(default="", max_length=512)
    permitted_use: str = Field(default="RESEARCH_ONLY", max_length=64)
    parallel_publications: list[dict[str, str]] = Field(default_factory=list)
    correction_notices: list[dict[str, str]] = Field(default_factory=list)
    section_page_map: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_archived_requirements(self) -> "GuidelineSourceCreate":
        if self.archive_status == ArchiveStatus.ARCHIVED:
            if not self.file_path or not self.sha256_checksum or not self.retrieved_at:
                raise ValueError(
                    "ARCHIVED guideline sources must include file_path, sha256_checksum, and retrieved_at."
                )
            if not re.fullmatch(r"[0-9a-fA-F]{64}", self.sha256_checksum):
                raise ValueError("sha256_checksum must be a 64-character hex string.")
        return self


class GuidelineSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    guideline_id: FrozenGuidelineId
    official_title: str
    issuing_body: str
    version_year: int
    publication_date: date | None
    source_url: str
    retrieved_at: datetime | None
    file_path: str | None
    sha256_checksum: str | None
    archive_status: ArchiveStatus
    section_page_map: dict[str, str]
    created_at: datetime


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of an archived guideline file."""
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_file_checksum(file_path: Path, expected_sha256: str) -> bool:
    """Verify an archived file matches its recorded SHA-256 checksum."""
    return compute_sha256(file_path).lower() == expected_sha256.lower()
