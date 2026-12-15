import uuid
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.database import Base


class ApplicabilityEvaluationRecord(Base):
    """Persisted applicability evaluation with frozen inputs for reproducible replay."""

    __tablename__ = "applicability_evaluations"
    __table_args__ = (
        CheckConstraint(
            "label IN ('APPLICABLE', 'NOT_APPLICABLE', 'UNKNOWN')",
            name="ck_applicability_evaluations_label",
        ),
        Index("ix_app_eval_patient_assessment", "patient_id", "assessment_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ro_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    ro_version_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("recommendation_objects.ro_version_id"),
        nullable=False,
        index=True,
    )
    guideline_id: Mapped[str] = mapped_column(String(16), nullable=False)
    assessed_as_of: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    max_age_days: Mapped[int] = mapped_column(Integer, nullable=False)
    interpreter_version: Mapped[str] = mapped_column(String(32), nullable=False)
    label: Mapped[str] = mapped_column(String(32), nullable=False)
    primary_unknown_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    unknown_reasons: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    missing_facts: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    facts_used: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    trace: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    snapshot_payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
