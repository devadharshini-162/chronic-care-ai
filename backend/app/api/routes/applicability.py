import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.domain.applicability.evaluator import evaluate_applicability
from app.domain.facts.snapshot import build_as_of_snapshot
from app.domain.recommendations.schemas import RecommendationObject, ReviewStatus
from app.persistence.database import get_db
from app.persistence.models.applicability import ApplicabilityEvaluationRecord
from app.persistence.models.patient import Assessment, Patient, PatientObservation
from app.persistence.models.recommendation import RecommendationObjectRecord

router = APIRouter(prefix="/applicability", tags=["applicability"])

MAX_BATCH_SIZE = 50


class EvaluateSingleRequest(BaseModel):
    patient_id: uuid.UUID
    assessment_id: uuid.UUID
    ro_version_id: str = Field(..., min_length=1, max_length=64)
    max_age_days: int = Field(default=180, ge=1)


class EvaluateBatchRequest(BaseModel):
    patient_id: uuid.UUID
    assessment_id: uuid.UUID
    ro_version_ids: list[str] = Field(..., min_length=1, max_length=MAX_BATCH_SIZE)
    max_age_days: int = Field(default=180, ge=1)

    @field_validator("ro_version_ids")
    @classmethod
    def reject_duplicate_ro_version_ids(cls, v: list[str]) -> list[str]:
        if len(v) != len(set(v)):
            raise ValueError("Duplicate ro_version_ids are not allowed in a batch.")
        return v


class ApplicabilityEvaluationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    assessment_id: uuid.UUID
    ro_id: str
    ro_version_id: str
    guideline_id: str
    assessed_as_of: datetime
    max_age_days: int
    interpreter_version: str
    label: str
    primary_unknown_reason: str | None
    unknown_reasons: dict[str, str]
    missing_facts: list[str]
    facts_used: list[str]
    trace: list[str]
    snapshot_payload: dict[str, Any]
    created_at: datetime


def _load_snapshot(
    db: Session,
    patient_id: uuid.UUID,
    assessment_id: uuid.UUID,
    max_age_days: int,
):
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise AppError(
            message=f"Patient {patient_id} not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="PATIENT_NOT_FOUND",
        )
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


def _load_executable_ro(db: Session, ro_version_id: str) -> RecommendationObject:
    record = db.get(RecommendationObjectRecord, ro_version_id)
    if record is None:
        raise AppError(
            message=f"RecommendationObject '{ro_version_id}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="RO_NOT_FOUND",
        )
    if (
        record.review_status != ReviewStatus.APPROVED.value
        or not record.is_executable
        or record.is_ambiguous
    ):
        raise AppError(
            message=f"RecommendationObject '{ro_version_id}' is not executable (status={record.review_status}).",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            error_code="RO_NOT_EXECUTABLE",
        )
    return RecommendationObject.model_validate(record.payload)


def _evaluate_and_persist(
    db: Session,
    ro: RecommendationObject,
    snapshot,
    max_age_days: int,
) -> ApplicabilityEvaluationRecord:
    res = evaluate_applicability(ro, snapshot)
    record = ApplicabilityEvaluationRecord(
        patient_id=snapshot.patient_id,
        assessment_id=snapshot.assessment_id,
        ro_id=res.ro_id,
        ro_version_id=res.ro_version_id,
        guideline_id=res.guideline_id,
        assessed_as_of=res.assessed_as_of,
        max_age_days=max_age_days,
        interpreter_version=res.interpreter_version,
        label=res.label.value,
        primary_unknown_reason=res.primary_unknown_reason,
        unknown_reasons=res.unknown_reasons,
        missing_facts=res.missing_facts,
        facts_used=res.facts_used,
        trace=res.trace,
        snapshot_payload=snapshot.model_dump(mode="json"),
    )
    db.add(record)
    return record


@router.post(
    "/evaluate",
    response_model=ApplicabilityEvaluationRead,
    status_code=status.HTTP_201_CREATED,
)
def evaluate_single(
    payload: EvaluateSingleRequest,
    db: Session = Depends(get_db),
) -> ApplicabilityEvaluationRecord:
    """Evaluate a single approved RO against a patient assessment snapshot and persist the result."""
    snapshot = _load_snapshot(
        db, payload.patient_id, payload.assessment_id, payload.max_age_days
    )
    ro = _load_executable_ro(db, payload.ro_version_id)
    record = _evaluate_and_persist(db, ro, snapshot, payload.max_age_days)
    db.commit()
    db.refresh(record)
    return record


@router.post(
    "/evaluate-batch",
    response_model=list[ApplicabilityEvaluationRead],
    status_code=status.HTTP_201_CREATED,
)
def evaluate_batch(
    payload: EvaluateBatchRequest,
    db: Session = Depends(get_db),
) -> list[ApplicabilityEvaluationRecord]:
    """Evaluate a bounded batch (max 50) of approved ROs against a patient assessment snapshot."""
    snapshot = _load_snapshot(
        db, payload.patient_id, payload.assessment_id, payload.max_age_days
    )
    records: list[ApplicabilityEvaluationRecord] = []
    for ro_version_id in payload.ro_version_ids:
        ro = _load_executable_ro(db, ro_version_id)
        records.append(_evaluate_and_persist(db, ro, snapshot, payload.max_age_days))
    db.commit()
    for rec in records:
        db.refresh(rec)
    return records


@router.get("/evaluations/{evaluation_id}", response_model=ApplicabilityEvaluationRead)
def get_evaluation(
    evaluation_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApplicabilityEvaluationRecord:
    """Retrieve a persisted applicability evaluation for reproducible replay."""
    record = db.get(ApplicabilityEvaluationRecord, evaluation_id)
    if record is None:
        raise AppError(
            message=f"Applicability evaluation {evaluation_id} not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="EVALUATION_NOT_FOUND",
        )
    return record
