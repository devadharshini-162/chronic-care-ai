import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel


class CoApplicabilityLabel(str, Enum):
    COMPATIBLE = "COMPATIBLE"
    CONFLICT = "CONFLICT"
    UNKNOWN = "UNKNOWN"
    NOT_EVALUATED = "NOT_EVALUATED"


class PairEligibilityInput(BaseModel):
    ro_version_id: str
    review_status: str = "APPROVED"
    is_executable: bool
    patient_id: uuid.UUID
    assessment_id: uuid.UUID
    assessed_as_of: datetime
    label: str
    corpus_version: str = "1.0"
    snapshot_hash: str | None = None


class PairEligibilityResult(BaseModel):
    eligible: bool
    label: CoApplicabilityLabel | None = None
    reason: str
    ro_a_version_id: str
    ro_b_version_id: str
    patient_id: uuid.UUID
    assessment_id: uuid.UUID
    assessed_as_of: datetime


def check_pair_eligibility(
    a: PairEligibilityInput,
    b: PairEligibilityInput,
) -> PairEligibilityResult:
    """Enforce S05-T01 pair eligibility gate: only co-applicable, approved ROs on the same snapshot."""

    def _ineligible(reason: str) -> PairEligibilityResult:
        return PairEligibilityResult(
            eligible=False,
            label=CoApplicabilityLabel.NOT_EVALUATED,
            reason=reason,
            ro_a_version_id=a.ro_version_id,
            ro_b_version_id=b.ro_version_id,
            patient_id=a.patient_id,
            assessment_id=a.assessment_id,
            assessed_as_of=a.assessed_as_of,
        )

    if a.ro_version_id == b.ro_version_id:
        return _ineligible("Cannot compare an RO version with itself.")
    if (
        a.review_status != "APPROVED"
        or b.review_status != "APPROVED"
        or not a.is_executable
        or not b.is_executable
    ):
        return _ineligible("Both ROs must be approved and executable.")
    if a.patient_id != b.patient_id:
        return _ineligible("Evaluations belong to different patients.")
    if a.assessment_id != b.assessment_id or a.assessed_as_of != b.assessed_as_of:
        return _ineligible("Evaluations do not share the same assessment snapshot and time.")
    if a.snapshot_hash is not None and b.snapshot_hash is not None and a.snapshot_hash != b.snapshot_hash:
        return _ineligible("Evaluations were computed against different patient snapshots.")
    if a.corpus_version != b.corpus_version:
        return _ineligible("Evaluations use mismatched corpus versions.")
    if a.label != "APPLICABLE" or b.label != "APPLICABLE":
        return _ineligible(f"Both ROs must be APPLICABLE (got {a.label} and {b.label}).")

    return PairEligibilityResult(
        eligible=True,
        label=None,
        reason="Both ROs are approved, executable, and APPLICABLE on the same snapshot.",
        ro_a_version_id=a.ro_version_id,
        ro_b_version_id=b.ro_version_id,
        patient_id=a.patient_id,
        assessment_id=a.assessment_id,
        assessed_as_of=a.assessed_as_of,
    )


def persist_pair_eligibility(
    db,
    eval_a_id: uuid.UUID,
    eval_b_id: uuid.UUID,
    result: PairEligibilityResult,
):
    """Persist a pair eligibility decision to co_applicability_evaluations."""
    from app.persistence.models.co_applicability import CoApplicabilityRecord

    record = CoApplicabilityRecord(
        patient_id=result.patient_id,
        assessment_id=result.assessment_id,
        assessed_as_of=result.assessed_as_of,
        ro_a_version_id=result.ro_a_version_id,
        ro_b_version_id=result.ro_b_version_id,
        eval_a_id=eval_a_id,
        eval_b_id=eval_b_id,
        eligible=result.eligible,
        label=(result.label or CoApplicabilityLabel.NOT_EVALUATED).value,
        reason=result.reason,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
