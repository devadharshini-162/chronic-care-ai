from datetime import date, datetime, timezone

from sqlalchemy import CheckConstraint, Date, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.database import Base


class GuidelineSource(Base):
    """Frozen guideline source document metadata and archive checksum."""

    __tablename__ = "guideline_sources"
    __table_args__ = (
        CheckConstraint(
            "guideline_id IN ('G01', 'G02', 'G03', 'G04', 'G05')",
            name="ck_guideline_sources_frozen_id",
        ),
        CheckConstraint(
            "archive_status IN ('ARCHIVED', 'PENDING_ARCHIVE')",
            name="ck_guideline_sources_archive_status",
        ),
    )

    guideline_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    official_title: Mapped[str] = mapped_column(String(256), nullable=False)
    issuing_body: Mapped[str] = mapped_column(String(128), nullable=False)
    version_year: Mapped[int] = mapped_column(Integer, nullable=False)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_url: Mapped[str] = mapped_column(String(512), nullable=False)
    retrieved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    file_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sha256_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    archive_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING_ARCHIVE"
    )
    licensing_notes: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    permitted_use: Mapped[str] = mapped_column(String(64), nullable=False, default="RESEARCH_ONLY")
    parallel_publications: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    correction_notices: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    section_page_map: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
