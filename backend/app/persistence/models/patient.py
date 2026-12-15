import uuid
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.persistence.database import Base


class Patient(Base):
    """Pseudonymous patient entity separated from clinical facts."""

    __tablename__ = "patients"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    pseudonym_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    assessments: Mapped[list["Assessment"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    observations: Mapped[list["PatientObservation"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )


class Assessment(Base):
    """Point-in-time assessment / snapshot anchor for a patient."""

    __tablename__ = "assessments"
    __table_args__ = (
        Index("ix_assessments_patient_assessed_at", "patient_id", "assessed_as_of"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
    )
    assessed_as_of: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    patient: Mapped["Patient"] = relationship(back_populates="assessments")


class PatientObservation(Base):
    """Timestamped, unit-aware clinical observation with provenance."""

    __tablename__ = "patient_observations"
    __table_args__ = (
        CheckConstraint(
            "validity_status IN ('VALID', 'INVALID', 'STALE', 'CONFLICTING')",
            name="ck_patient_observations_validity_status",
        ),
        Index("ix_observations_patient_observed_at", "patient_id", "observed_at"),
        Index(
            "ix_observations_patient_code_observed_at",
            "patient_id",
            "code",
            "observed_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    source: Mapped[str] = mapped_column(String(128), nullable=False)
    provenance: Mapped[str] = mapped_column(String(128), nullable=False)
    validity_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="VALID"
    )

    patient: Mapped["Patient"] = relationship(back_populates="observations")
