import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.database import Base


class RecommendationObjectRecord(Base):
    """Persisted versioned Recommendation Object (RO) with review state."""

    __tablename__ = "recommendation_objects"
    __table_args__ = (
        CheckConstraint(
            "review_status IN ('DRAFT', 'REVIEWED', 'NEEDS_CLARIFICATION', 'APPROVED', 'AMBIGUOUS', 'REJECTED')",
            name="ck_recommendation_objects_review_status",
        ),
        Index("ix_ro_ro_id_status", "ro_id", "review_status"),
    )

    ro_version_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    ro_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    previous_version_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("recommendation_objects.ro_version_id"),
        nullable=True,
    )
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    guideline_id: Mapped[str] = mapped_column(
        String(16),
        ForeignKey("guideline_sources.guideline_id"),
        nullable=False,
    )
    guideline_version_year: Mapped[int] = mapped_column(Integer, nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    is_executable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_ambiguous: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    extraction_source: Mapped[str] = mapped_column(String(128), nullable=False)
    reviewer_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class RecommendationAuditEvent(Base):
    """Immutable audit trail of RO review transitions."""

    __tablename__ = "recommendation_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    ro_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    ro_version_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("recommendation_objects.ro_version_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(64), nullable=False, default="reviewer")
    previous_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    changed_fields: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    notes: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
