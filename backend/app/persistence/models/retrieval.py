import uuid
from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.database import Base


class GuidelineChunkRecord(Base):
    """Citation-safe guideline text chunk with separate original and normalized text."""

    __tablename__ = "guideline_chunks"
    __table_args__ = (
        Index("ix_chunks_guideline_version_page", "guideline_id", "version_year", "pdf_page"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    chunk_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    guideline_id: Mapped[str] = mapped_column(
        String(16),
        ForeignKey("guideline_sources.guideline_id"),
        nullable=False,
        index=True,
    )
    version_year: Mapped[int] = mapped_column(Integer, nullable=False)
    pdf_page: Mapped[int] = mapped_column(Integer, nullable=False)
    section: Mapped[str | None] = mapped_column(String(256), nullable=True)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_text: Mapped[str] = mapped_column(Text, nullable=False)
    span_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(384), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
