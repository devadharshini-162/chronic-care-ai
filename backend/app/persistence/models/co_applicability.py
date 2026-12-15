import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.database import Base


class CoApplicabilityRecord(Base):
    """Persisted pair eligibility and co-applicability evaluation."""

    __tablename__ = "co_applicability_evaluations"
    __table_args__ = (
        CheckConstraint(
            "label IN ('COMPATIBLE', 'CONFLICT', 'UNKNOWN', 'NOT_EVALUATED')",
            name="ck_co_app_label",
        ),
        CheckConstraint(
            "eligible OR label = 'NOT_EVALUATED'",
            name="ck_co_app_ineligible_not_evaluated",
        ),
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
    assessed_as_of: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    ro_a_version_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("recommendation_objects.ro_version_id"),
        nullable=False,
    )
    ro_b_version_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("recommendation_objects.ro_version_id"),
        nullable=False,
    )
    eval_a_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applicability_evaluations.id", ondelete="CASCADE"),
        nullable=False,
    )
    eval_b_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applicability_evaluations.id", ondelete="CASCADE"),
        nullable=False,
    )
    eligible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    label: Mapped[str] = mapped_column(String(32), nullable=False)
    rule_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rule_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    interaction_class: Mapped[str | None] = mapped_column(String(64), nullable=True)
    supporting_evidence: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    doctor_explanation: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    decision_trace: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    reason: Mapped[str] = mapped_column(String(512), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
