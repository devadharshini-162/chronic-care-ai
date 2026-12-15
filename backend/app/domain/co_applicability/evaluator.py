import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.co_applicability.eligibility import (
    CoApplicabilityLabel,
    PairEligibilityResult,
)
from app.domain.facts.snapshot import FactStatus, PatientSnapshot


class PairRule(BaseModel):
    """Explicit, reviewed pair-level interaction rule."""

    model_config = ConfigDict(frozen=True)

    rule_id: str = Field(..., min_length=1, max_length=64)
    rule_version: str = Field(default="1.0.0", min_length=1, max_length=32)
    interaction_class: str = Field(..., min_length=1, max_length=64)
    ro_a_id: str = Field(..., min_length=1, max_length=64)
    ro_b_id: str = Field(..., min_length=1, max_length=64)
    outcome: CoApplicabilityLabel
    rationale: str = Field(..., min_length=1)
    supporting_evidence: tuple[str, ...] = Field(default_factory=tuple)
    required_facts: tuple[str, ...] = Field(default_factory=tuple)
    review_status: str = Field(default="DRAFT", min_length=1, max_length=32)
    reviewer_id: str | None = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def validate_conflict_evidence(self) -> "PairRule":
        if self.outcome == CoApplicabilityLabel.NOT_EVALUATED:
            raise ValueError("PairRule outcome cannot be NOT_EVALUATED.")
        if self.outcome == CoApplicabilityLabel.CONFLICT and not self.supporting_evidence:
            raise ValueError("Every CONFLICT PairRule must include supporting_evidence.")
        if self.review_status == "APPROVED" and not (self.reviewer_id and self.reviewer_id.strip()):
            raise ValueError("APPROVED PairRule must include reviewer_id.")
        return self


class CoApplicabilityResult(BaseModel):
    ro_a_version_id: str
    ro_b_version_id: str
    patient_id: uuid.UUID
    assessment_id: uuid.UUID
    assessed_as_of: datetime
    label: CoApplicabilityLabel
    rule_id: str | None = None
    rule_version: str | None = None
    interaction_class: str | None = None
    rationale: str
    supporting_evidence: list[str] = Field(default_factory=list)


def evaluate_pair(
    eligibility: PairEligibilityResult,
    ro_a_id: str,
    ro_b_id: str,
    rules: list[PairRule],
    snapshot: PatientSnapshot | None = None,
) -> CoApplicabilityResult:
    """Evaluate an eligible RO pair using explicit reviewed pair rules only."""
    if not eligibility.eligible:
        return CoApplicabilityResult(
            ro_a_version_id=eligibility.ro_a_version_id,
            ro_b_version_id=eligibility.ro_b_version_id,
            patient_id=eligibility.patient_id,
            assessment_id=eligibility.assessment_id,
            assessed_as_of=eligibility.assessed_as_of,
            label=CoApplicabilityLabel.NOT_EVALUATED,
            rationale=eligibility.reason,
        )

    target_pair = {ro_a_id, ro_b_id}
    matched = next((r for r in rules if {r.ro_a_id, r.ro_b_id} == target_pair), None)
    if matched is None:
        return CoApplicabilityResult(
            ro_a_version_id=eligibility.ro_a_version_id,
            ro_b_version_id=eligibility.ro_b_version_id,
            patient_id=eligibility.patient_id,
            assessment_id=eligibility.assessment_id,
            assessed_as_of=eligibility.assessed_as_of,
            label=CoApplicabilityLabel.UNKNOWN,
            rationale="No reviewed pair rule exists; never infer conflict from text similarity.",
        )

    if matched.review_status != "APPROVED":
        return CoApplicabilityResult(
            ro_a_version_id=eligibility.ro_a_version_id,
            ro_b_version_id=eligibility.ro_b_version_id,
            patient_id=eligibility.patient_id,
            assessment_id=eligibility.assessment_id,
            assessed_as_of=eligibility.assessed_as_of,
            label=CoApplicabilityLabel.UNKNOWN,
            rule_id=matched.rule_id,
            interaction_class=matched.interaction_class,
            rationale=f"Pair rule '{matched.rule_id}' is not APPROVED (status={matched.review_status}).",
        )

    if matched.required_facts:
        if snapshot is None:
            return CoApplicabilityResult(
                ro_a_version_id=eligibility.ro_a_version_id,
                ro_b_version_id=eligibility.ro_b_version_id,
                patient_id=eligibility.patient_id,
                assessment_id=eligibility.assessment_id,
                assessed_as_of=eligibility.assessed_as_of,
                label=CoApplicabilityLabel.UNKNOWN,
                rule_id=matched.rule_id,
                interaction_class=matched.interaction_class,
                rationale="Patient snapshot required to evaluate pair rule.",
            )
        for fact_code in matched.required_facts:
            fact = snapshot.facts.get(fact_code.strip().lower())
            if fact is None or fact.status != FactStatus.VALID:
                return CoApplicabilityResult(
                    ro_a_version_id=eligibility.ro_a_version_id,
                    ro_b_version_id=eligibility.ro_b_version_id,
                    patient_id=eligibility.patient_id,
                    assessment_id=eligibility.assessment_id,
                    assessed_as_of=eligibility.assessed_as_of,
                    label=CoApplicabilityLabel.UNKNOWN,
                    rule_id=matched.rule_id,
                    interaction_class=matched.interaction_class,
                    rationale=f"Insufficient valid evidence for required pair fact '{fact_code}'.",
                )

    return CoApplicabilityResult(
        ro_a_version_id=eligibility.ro_a_version_id,
        ro_b_version_id=eligibility.ro_b_version_id,
        patient_id=eligibility.patient_id,
        assessment_id=eligibility.assessment_id,
        assessed_as_of=eligibility.assessed_as_of,
        label=matched.outcome,
        rule_id=matched.rule_id,
        rule_version=matched.rule_version,
        interaction_class=matched.interaction_class,
        rationale=matched.rationale,
        supporting_evidence=list(matched.supporting_evidence),
    )
