import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.domain.co_applicability.eligibility import (
    CoApplicabilityLabel,
    PairEligibilityInput,
    check_pair_eligibility,
)
from app.domain.co_applicability.evaluator import PairRule, evaluate_pair
from app.domain.facts.snapshot import PatientSnapshot
from app.persistence.database import get_db
from app.persistence.models.applicability import ApplicabilityEvaluationRecord
from app.persistence.models.co_applicability import CoApplicabilityRecord
from app.persistence.models.recommendation import RecommendationObjectRecord

router = APIRouter(prefix="/co-applicability", tags=["co-applicability"])

MAX_PAIR_BATCH_SIZE = 50


class PairReference(BaseModel):
    eval_a_id: uuid.UUID
    eval_b_id: uuid.UUID


class EvaluatePairRequest(BaseModel):
    eval_a_id: uuid.UUID
    eval_b_id: uuid.UUID
    rules: list[PairRule] = Field(default_factory=list)


class EvaluatePairBatchRequest(BaseModel):
    pairs: list[PairReference] = Field(..., min_length=1, max_length=MAX_PAIR_BATCH_SIZE)
    rules: list[PairRule] = Field(default_factory=list)


class CoApplicabilityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    assessment_id: uuid.UUID
    assessed_as_of: datetime
    ro_a_version_id: str
    ro_b_version_id: str
    eval_a_id: uuid.UUID
    eval_b_id: uuid.UUID
    eligible: bool
    label: str
    rule_id: str | None
    rule_version: str | None
    interaction_class: str | None
    supporting_evidence: list[str]
    doctor_explanation: str
    decision_trace: list[str]
    reason: str
    created_at: datetime


def _doctor_explanation(label: CoApplicabilityLabel, rule_id: str | None, rationale: str) -> str:
    if label == CoApplicabilityLabel.CONFLICT:
        return (
            f"Clinical conflict identified under reviewed rule {rule_id}: {rationale} "
            "Clinician review is required."
        )
    if label == CoApplicabilityLabel.COMPATIBLE:
        return f"Recommendations are compatible under reviewed rule {rule_id}: {rationale}"
    if label == CoApplicabilityLabel.UNKNOWN:
        return (
            f"Co-applicability is UNKNOWN ({rationale}). "
            "Wording differences alone do not establish a clinical conflict."
        )
    return f"Pair was not evaluated ({rationale})."


def _evaluate_pair_and_persist(
    db: Session,
    eval_a_id: uuid.UUID,
    eval_b_id: uuid.UUID,
    rules: list[PairRule],
) -> CoApplicabilityRecord:
    eval_a = db.get(ApplicabilityEvaluationRecord, eval_a_id)
    eval_b = db.get(ApplicabilityEvaluationRecord, eval_b_id)
    if eval_a is None or eval_b is None:
        raise AppError(
            message="One or both applicability evaluations were not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="EVALUATION_NOT_FOUND",
        )

    ro_a = db.get(RecommendationObjectRecord, eval_a.ro_version_id)
    ro_b = db.get(RecommendationObjectRecord, eval_b.ro_version_id)
    if ro_a is None or ro_b is None:
        raise AppError(
            message="One or both recommendation object versions were not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="RO_NOT_FOUND",
        )

    elig = check_pair_eligibility(
        PairEligibilityInput(
            ro_version_id=eval_a.ro_version_id,
            review_status=ro_a.review_status,
            is_executable=ro_a.is_executable,
            patient_id=eval_a.patient_id,
            assessment_id=eval_a.assessment_id,
            assessed_as_of=eval_a.assessed_as_of,
            label=eval_a.label,
        ),
        PairEligibilityInput(
            ro_version_id=eval_b.ro_version_id,
            review_status=ro_b.review_status,
            is_executable=ro_b.is_executable,
            patient_id=eval_b.patient_id,
            assessment_id=eval_b.assessment_id,
            assessed_as_of=eval_b.assessed_as_of,
            label=eval_b.label,
        ),
    )

    snapshot = PatientSnapshot.model_validate(eval_a.snapshot_payload) if eval_a.snapshot_payload else None
    result = evaluate_pair(elig, eval_a.ro_id, eval_b.ro_id, rules, snapshot=snapshot)
    explanation = _doctor_explanation(result.label, result.rule_id, result.rationale)
    trace = [
        f"Eligibility: eligible={elig.eligible}, reason={elig.reason}",
        f"Evaluation: label={result.label.value}, rule_id={result.rule_id}",
    ]

    record = CoApplicabilityRecord(
        patient_id=elig.patient_id,
        assessment_id=elig.assessment_id,
        assessed_as_of=elig.assessed_as_of,
        ro_a_version_id=elig.ro_a_version_id,
        ro_b_version_id=elig.ro_b_version_id,
        eval_a_id=eval_a.id,
        eval_b_id=eval_b.id,
        eligible=elig.eligible,
        label=result.label.value,
        rule_id=result.rule_id,
        rule_version=result.rule_version,
        interaction_class=result.interaction_class,
        supporting_evidence=result.supporting_evidence,
        doctor_explanation=explanation,
        decision_trace=trace,
        reason=result.rationale,
    )
    db.add(record)
    return record


@router.post("/evaluate", response_model=CoApplicabilityRead, status_code=status.HTTP_201_CREATED)
def evaluate_single_pair(
    payload: EvaluatePairRequest,
    db: Session = Depends(get_db),
) -> CoApplicabilityRecord:
    """Evaluate a single RO pair for co-applicability and persist the audit record."""
    record = _evaluate_pair_and_persist(db, payload.eval_a_id, payload.eval_b_id, payload.rules)
    db.commit()
    db.refresh(record)
    return record


@router.post("/evaluate-batch", response_model=list[CoApplicabilityRead], status_code=status.HTTP_201_CREATED)
def evaluate_pair_batch(
    payload: EvaluatePairBatchRequest,
    db: Session = Depends(get_db),
) -> list[CoApplicabilityRecord]:
    """Evaluate a bounded batch (max 50) of RO pairs and persist all results."""
    records = [
        _evaluate_pair_and_persist(db, p.eval_a_id, p.eval_b_id, payload.rules)
        for p in payload.pairs
    ]
    db.commit()
    for rec in records:
        db.refresh(rec)
    return records


@router.get("/evaluations/{evaluation_id}", response_model=CoApplicabilityRead)
def get_co_applicability_evaluation(
    evaluation_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> CoApplicabilityRecord:
    """Retrieve a persisted co-applicability evaluation for audit replay."""
    record = db.get(CoApplicabilityRecord, evaluation_id)
    if record is None:
        raise AppError(
            message=f"Co-applicability evaluation {evaluation_id} not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="CO_APPLICABILITY_NOT_FOUND",
        )
    return record
