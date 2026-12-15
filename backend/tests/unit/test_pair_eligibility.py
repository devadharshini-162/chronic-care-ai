import uuid
from datetime import datetime, timedelta, timezone

from app.domain.co_applicability.eligibility import (
    CoApplicabilityLabel,
    PairEligibilityInput,
    check_pair_eligibility,
)


def _inp(
    ro_vid: str = "RO-A-v-1",
    *,
    is_executable: bool = True,
    patient_id: uuid.UUID | None = None,
    assessment_id: uuid.UUID | None = None,
    assessed_as_of: datetime | None = None,
    label: str = "APPLICABLE",
    corpus_version: str = "1.0",
) -> PairEligibilityInput:
    return PairEligibilityInput(
        ro_version_id=ro_vid,
        is_executable=is_executable,
        patient_id=patient_id or uuid.uuid4(),
        assessment_id=assessment_id or uuid.uuid4(),
        assessed_as_of=assessed_as_of or datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc),
        label=label,
        corpus_version=corpus_version,
    )


def test_eligible_pair() -> None:
    pid, aid = uuid.uuid4(), uuid.uuid4()
    t0 = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    res = check_pair_eligibility(
        _inp("RO-A-v-1", patient_id=pid, assessment_id=aid, assessed_as_of=t0),
        _inp("RO-B-v-1", patient_id=pid, assessment_id=aid, assessed_as_of=t0),
    )
    assert res.eligible is True
    assert res.label is None


def test_ineligible_cases_return_not_evaluated() -> None:
    pid, aid = uuid.uuid4(), uuid.uuid4()
    t0 = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)

    # Different patient
    r1 = check_pair_eligibility(
        _inp("RO-A-v-1", patient_id=pid, assessment_id=aid, assessed_as_of=t0),
        _inp("RO-B-v-1", patient_id=uuid.uuid4(), assessment_id=aid, assessed_as_of=t0),
    )
    assert r1.eligible is False and r1.label == CoApplicabilityLabel.NOT_EVALUATED

    # Different assessment time
    r2 = check_pair_eligibility(
        _inp("RO-A-v-1", patient_id=pid, assessment_id=aid, assessed_as_of=t0),
        _inp("RO-B-v-1", patient_id=pid, assessment_id=aid, assessed_as_of=t0 + timedelta(days=1)),
    )
    assert r2.eligible is False and r2.label == CoApplicabilityLabel.NOT_EVALUATED

    # NOT_APPLICABLE or UNKNOWN
    for bad_label in ("NOT_APPLICABLE", "UNKNOWN"):
        r3 = check_pair_eligibility(
            _inp("RO-A-v-1", patient_id=pid, assessment_id=aid, assessed_as_of=t0),
            _inp("RO-B-v-1", patient_id=pid, assessment_id=aid, assessed_as_of=t0, label=bad_label),
        )
        assert r3.eligible is False and r3.label == CoApplicabilityLabel.NOT_EVALUATED

    # Draft / non-executable RO
    r4 = check_pair_eligibility(
        _inp("RO-A-v-1", patient_id=pid, assessment_id=aid, assessed_as_of=t0, is_executable=False),
        _inp("RO-B-v-1", patient_id=pid, assessment_id=aid, assessed_as_of=t0),
    )
    assert r4.eligible is False and r4.label == CoApplicabilityLabel.NOT_EVALUATED

    # Mismatched corpus versions
    r5 = check_pair_eligibility(
        _inp("RO-A-v-1", patient_id=pid, assessment_id=aid, assessed_as_of=t0, corpus_version="1.0"),
        _inp("RO-B-v-1", patient_id=pid, assessment_id=aid, assessed_as_of=t0, corpus_version="2.0"),
    )
    assert r5.eligible is False and r5.label == CoApplicabilityLabel.NOT_EVALUATED


def test_snapshot_hash_mismatch_and_non_approved_ro() -> None:
    pid, aid = uuid.uuid4(), uuid.uuid4()
    t0 = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)

    r_hash = check_pair_eligibility(
        PairEligibilityInput(
            ro_version_id="RO-A-v-1",
            review_status="APPROVED",
            is_executable=True,
            patient_id=pid,
            assessment_id=aid,
            assessed_as_of=t0,
            label="APPLICABLE",
            snapshot_hash="hash-1",
        ),
        PairEligibilityInput(
            ro_version_id="RO-B-v-1",
            review_status="APPROVED",
            is_executable=True,
            patient_id=pid,
            assessment_id=aid,
            assessed_as_of=t0,
            label="APPLICABLE",
            snapshot_hash="hash-2",
        ),
    )
    assert r_hash.eligible is False and r_hash.label == CoApplicabilityLabel.NOT_EVALUATED

    r_status = check_pair_eligibility(
        PairEligibilityInput(
            ro_version_id="RO-A-v-1",
            review_status="DRAFT",
            is_executable=True,
            patient_id=pid,
            assessment_id=aid,
            assessed_as_of=t0,
            label="APPLICABLE",
        ),
        PairEligibilityInput(
            ro_version_id="RO-B-v-1",
            review_status="APPROVED",
            is_executable=True,
            patient_id=pid,
            assessment_id=aid,
            assessed_as_of=t0,
            label="APPLICABLE",
        ),
    )
    assert r_status.eligible is False and r_status.label == CoApplicabilityLabel.NOT_EVALUATED
