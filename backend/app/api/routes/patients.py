import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.domain.facts.snapshot import PatientSnapshot, build_as_of_snapshot
from app.domain.facts.units import normalize_observation
from app.domain.patients.schemas import (
    AssessmentRead,
    ObservationRead,
    PatientCreate,
    PatientRead,
    ValidityStatus,
    _require_non_blank,
    _require_tz_aware,
)
from app.persistence.database import get_db
from app.persistence.models.patient import Assessment, Patient, PatientObservation

router = APIRouter(tags=["patients"])


class AssessmentCreateRequest(BaseModel):
    assessed_as_of: datetime

    @field_validator("assessed_as_of")
    @classmethod
    def validate_assessed_as_of(cls, v: datetime) -> datetime:
        return _require_tz_aware(v)


class ObservationCreateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    value: float
    unit: str = Field(..., min_length=1, max_length=32)
    observed_at: datetime
    recorded_at: datetime
    source: str = Field(..., min_length=1, max_length=128)
    provenance: str = Field(..., min_length=1, max_length=128)
    validity_status: ValidityStatus = ValidityStatus.VALID

    @field_validator("code", "name", "unit", "source", "provenance")
    @classmethod
    def validate_non_blank(cls, v: str) -> str:
        return _require_non_blank(v)

    @field_validator("observed_at", "recorded_at")
    @classmethod
    def validate_datetimes(cls, v: datetime) -> datetime:
        return _require_tz_aware(v)


def _get_patient_or_404(db: Session, patient_id: uuid.UUID) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise AppError(
            message=f"Patient {patient_id} not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="PATIENT_NOT_FOUND",
        )
    return patient


@router.post(
    "/patients",
    response_model=PatientRead,
    status_code=status.HTTP_201_CREATED,
)
def create_patient(
    payload: PatientCreate,
    db: Session = Depends(get_db),
) -> Patient:
    """Create a pseudonymous patient record."""
    patient = Patient(pseudonym_id=payload.pseudonym_id)
    db.add(patient)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            message=f"Patient with pseudonym '{payload.pseudonym_id}' already exists.",
            status_code=status.HTTP_409_CONFLICT,
            error_code="DUPLICATE_PATIENT",
        ) from exc
    db.refresh(patient)
    return patient


@router.get("/patients/{patient_id}", response_model=PatientRead)
def get_patient(
    patient_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> Patient:
    """Retrieve a pseudonymous patient by ID."""
    return _get_patient_or_404(db, patient_id)


@router.post(
    "/patients/{patient_id}/assessments",
    response_model=AssessmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_assessment(
    patient_id: uuid.UUID,
    payload: AssessmentCreateRequest,
    db: Session = Depends(get_db),
) -> Assessment:
    """Create a point-in-time assessment for a patient."""
    _get_patient_or_404(db, patient_id)
    assessment = Assessment(
        patient_id=patient_id,
        assessed_as_of=payload.assessed_as_of,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return assessment


@router.get(
    "/patients/{patient_id}/assessments",
    response_model=list[AssessmentRead],
)
def list_patient_assessments(
    patient_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[Assessment]:
    """List assessments for a patient ordered by assessment time descending."""
    _get_patient_or_404(db, patient_id)
    stmt = (
        select(Assessment)
        .where(Assessment.patient_id == patient_id)
        .order_by(Assessment.assessed_as_of.desc())
    )
    return list(db.scalars(stmt).all())


@router.get("/assessments/{assessment_id}", response_model=AssessmentRead)
def get_assessment(
    assessment_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> Assessment:
    """Retrieve a single assessment by ID."""
    assessment = db.get(Assessment, assessment_id)
    if assessment is None:
        raise AppError(
            message=f"Assessment {assessment_id} not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="ASSESSMENT_NOT_FOUND",
        )
    return assessment


@router.post(
    "/patients/{patient_id}/observations",
    response_model=ObservationRead,
    status_code=status.HTTP_201_CREATED,
)
def add_observation(
    patient_id: uuid.UUID,
    payload: ObservationCreateRequest,
    db: Session = Depends(get_db),
) -> PatientObservation:
    """Add a timestamped observation to a patient."""
    _get_patient_or_404(db, patient_id)
    normalize_observation(payload.code, payload.value, payload.unit)
    obs = PatientObservation(
        patient_id=patient_id,
        code=payload.code,
        name=payload.name,
        value=payload.value,
        unit=payload.unit,
        observed_at=payload.observed_at,
        recorded_at=payload.recorded_at,
        source=payload.source,
        provenance=payload.provenance,
        validity_status=payload.validity_status.value,
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)
    return obs


@router.get(
    "/patients/{patient_id}/observations",
    response_model=list[ObservationRead],
)
def list_patient_observations(
    patient_id: uuid.UUID,
    assessment_id: uuid.UUID | None = Query(default=None),
    code: str | None = Query(default=None),
    start_at: datetime | None = Query(default=None),
    end_at: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[PatientObservation]:
    """Retrieve observations for a patient, optionally filtered by assessment, code, or time range."""
    _get_patient_or_404(db, patient_id)

    stmt = select(PatientObservation).where(PatientObservation.patient_id == patient_id)

    if assessment_id is not None:
        assessment = db.get(Assessment, assessment_id)
        if assessment is None or assessment.patient_id != patient_id:
            raise AppError(
                message=f"Assessment {assessment_id} not found for patient {patient_id}.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="ASSESSMENT_NOT_FOUND",
            )
        stmt = stmt.where(PatientObservation.observed_at <= assessment.assessed_as_of)

    if code is not None:
        stmt = stmt.where(PatientObservation.code == code)
    if start_at is not None:
        stmt = stmt.where(PatientObservation.observed_at >= start_at)
    if end_at is not None:
        stmt = stmt.where(PatientObservation.observed_at <= end_at)

    stmt = stmt.order_by(PatientObservation.observed_at.desc())
    return list(db.scalars(stmt).all())


@router.get(
    "/patients/{patient_id}/assessments/{assessment_id}/snapshot",
    response_model=PatientSnapshot,
)
def get_assessment_snapshot(
    patient_id: uuid.UUID,
    assessment_id: uuid.UUID,
    max_age_days: int = Query(default=180, ge=1),
    db: Session = Depends(get_db),
) -> PatientSnapshot:
    """Build an as-of fact snapshot for a patient assessment."""
    _get_patient_or_404(db, patient_id)
    assessment = db.get(Assessment, assessment_id)
    if assessment is None or assessment.patient_id != patient_id:
        raise AppError(
            message=f"Assessment {assessment_id} not found for patient {patient_id}.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="ASSESSMENT_NOT_FOUND",
        )

    observations = list(
        db.scalars(
            select(PatientObservation).where(PatientObservation.patient_id == patient_id)
        ).all()
    )
    return build_as_of_snapshot(
        patient_id=patient_id,
        assessment_id=assessment.id,
        assessed_as_of=assessment.assessed_as_of,
        observations=observations,
        max_age_days=max_age_days,
    )
