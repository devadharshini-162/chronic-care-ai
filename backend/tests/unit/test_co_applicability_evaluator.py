import uuid
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.domain.co_applicability.eligibility import (
    CoApplicabilityLabel,
    PairEligibilityResult,
)
from app.domain.co_applicability.evaluator import PairRule, evaluate_pair
from app.domain.facts.snapshot import FactStatus, PatientSnapshot, SnapshotFact


def _elig(eligible: bool = True) -> PairEligibilityResult:
    return PairEligibilityResult(
        eligible=eligible,
        label=None if eligible else CoApplicabilityLabel.NOT_EVALUATED,
        reason="Eligible" if eligible else "Ineligible",
        ro_a_version_id="RO-A-v-1",
        ro_b_version_id="RO-B-v-1",
        patient_id=uuid.uuid4(),
        assessment_id=uuid.uuid4(),
        assessed_as_of=datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc),
    )


def _golden_rules() -> list[PairRule]:
    return [
        PairRule(
            rule_id="PR-001",
            interaction_class="COMPLEMENTARY_THERAPY",
            ro_a_id="RO-G01-SGLT2I",
            ro_b_id="RO-G03-RASI",
            outcome=CoApplicabilityLabel.COMPATIBLE,
            rationale="SGLT2i and RASi are complementary in T2DM/CKD/HTN.",
            supporting_evidence=("G04 Ch 1", "G05 Consensus"),
            review_status="APPROVED",
            reviewer_id="project_team",
        ),
        PairRule(
            rule_id="PR-002",
            interaction_class="CONTRAINDICATED_COMBINATION",
            ro_a_id="RO-G03-ACEI",
            ro_b_id="RO-G03-ARB",
            outcome=CoApplicabilityLabel.CONFLICT,
            rationale="Dual RAS blockade (ACEi + ARB) is contraindicated.",
            supporting_evidence=("G03 2025 BP Guideline",),
            review_status="APPROVED",
            reviewer_id="project_team",
        ),
        PairRule(
            rule_id="PR-003",
            interaction_class="ADDITIVE_HYPERKALEMIA_RISK",
            ro_a_id="RO-G04-MRA",
            ro_b_id="RO-G03-ACEI",
            outcome=CoApplicabilityLabel.COMPATIBLE,
            rationale="Compatible when serum potassium is valid and monitored.",
            supporting_evidence=("G04 Ch 1",),
            required_facts=("potassium",),
            review_status="APPROVED",
            reviewer_id="project_team",
        ),
    ]


def test_golden_compatible_and_conflict_pairs() -> None:
    elig = _elig(True)
    rules = _golden_rules()

    comp = evaluate_pair(elig, "RO-G01-SGLT2I", "RO-G03-RASI", rules)
    assert comp.label == CoApplicabilityLabel.COMPATIBLE
    assert comp.rule_id == "PR-001"

    conf = evaluate_pair(elig, "RO-G03-ACEI", "RO-G03-ARB", rules)
    assert conf.label == CoApplicabilityLabel.CONFLICT
    assert conf.rule_id == "PR-002"
    assert len(conf.supporting_evidence) >= 1


def test_false_conflict_regression_and_missing_evidence() -> None:
    elig = _elig(True)
    rules = _golden_rules()

    # Unmapped pair with no reviewed rule -> UNKNOWN (never inferred CONFLICT)
    unmapped = evaluate_pair(elig, "RO-G01-TEXT-A", "RO-G03-TEXT-B", rules)
    assert unmapped.label == CoApplicabilityLabel.UNKNOWN

    # Missing required pair fact (potassium) -> UNKNOWN
    empty_snap = PatientSnapshot(
        patient_id=elig.patient_id,
        assessed_as_of=elig.assessed_as_of,
        facts={},
    )
    missing_k = evaluate_pair(elig, "RO-G04-MRA", "RO-G03-ACEI", rules, snapshot=empty_snap)
    assert missing_k.label == CoApplicabilityLabel.UNKNOWN

    # Valid potassium -> COMPATIBLE
    valid_snap = PatientSnapshot(
        patient_id=elig.patient_id,
        assessed_as_of=elig.assessed_as_of,
        facts={"potassium": SnapshotFact(code="potassium", status=FactStatus.VALID, canonical_value=4.3)},
    )
    ok_k = evaluate_pair(elig, "RO-G04-MRA", "RO-G03-ACEI", rules, snapshot=valid_snap)
    assert ok_k.label == CoApplicabilityLabel.COMPATIBLE


def test_ineligible_pair_returns_not_evaluated_and_conflict_requires_evidence() -> None:
    res = evaluate_pair(_elig(False), "RO-G03-ACEI", "RO-G03-ARB", _golden_rules())
    assert res.label == CoApplicabilityLabel.NOT_EVALUATED

    with pytest.raises(ValidationError):
        PairRule(
            rule_id="PR-BAD",
            interaction_class="TEST",
            ro_a_id="A",
            ro_b_id="B",
            outcome=CoApplicabilityLabel.CONFLICT,
            rationale="Missing evidence",
            supporting_evidence=(),
        )


def test_unreviewed_rule_with_arbitrary_evidence_cannot_produce_conflict() -> None:
    draft_conflict = PairRule(
        rule_id="PR-DRAFT",
        interaction_class="CONTRAINDICATED_COMBINATION",
        ro_a_id="RO-X",
        ro_b_id="RO-Y",
        outcome=CoApplicabilityLabel.CONFLICT,
        rationale="Draft rule",
        supporting_evidence=("arbitrary string",),
        review_status="DRAFT",
    )
    res = evaluate_pair(_elig(True), "RO-X", "RO-Y", [draft_conflict])
    assert res.label == CoApplicabilityLabel.UNKNOWN

    with pytest.raises(ValidationError):
        PairRule(
            rule_id="PR-NO-REV",
            interaction_class="TEST",
            ro_a_id="A",
            ro_b_id="B",
            outcome=CoApplicabilityLabel.COMPATIBLE,
            rationale="Missing reviewer_id",
            review_status="APPROVED",
            reviewer_id=None,
        )
