import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.domain.applicability.predicates import (
    PREDICATE_INTERPRETER_VERSION,
    PredicateOutcome,
    evaluate_predicate,
    validate_predicate,
)
from app.domain.facts.snapshot import FactStatus, PatientSnapshot, SnapshotFact


def _snapshot(**facts: SnapshotFact) -> PatientSnapshot:
    return PatientSnapshot(
        patient_id=uuid.uuid4(),
        assessed_as_of=datetime(2026, 12, 15, tzinfo=timezone.utc),
        facts=facts,
    )


def _valid_fact(code: str, value: float, unit: str = "unit") -> SnapshotFact:
    return SnapshotFact(
        code=code,
        status=FactStatus.VALID,
        canonical_value=value,
        canonical_unit=unit,
        original_value=value,
        original_unit=unit,
    )


def test_all_supported_operators() -> None:
    snap = _snapshot(egfr=_valid_fact("egfr", 45.0), hba1c=_valid_fact("hba1c", 7.5))

    assert evaluate_predicate({"fact": "egfr", "op": "==", "value": 45.0}, snap).outcome == PredicateOutcome.TRUE
    assert evaluate_predicate({"fact": "egfr", "op": "!=", "value": 50.0}, snap).outcome == PredicateOutcome.TRUE
    assert evaluate_predicate({"fact": "egfr", "op": "<", "value": 60.0}, snap).outcome == PredicateOutcome.TRUE
    assert evaluate_predicate({"fact": "egfr", "op": "<=", "value": 45.0}, snap).outcome == PredicateOutcome.TRUE
    assert evaluate_predicate({"fact": "egfr", "op": ">", "value": 20.0}, snap).outcome == PredicateOutcome.TRUE
    assert evaluate_predicate({"fact": "egfr", "op": ">=", "value": 45.0}, snap).outcome == PredicateOutcome.TRUE
    assert evaluate_predicate({"fact": "egfr", "op": "in", "value": [30.0, 45.0]}, snap).outcome == PredicateOutcome.TRUE
    assert evaluate_predicate({"fact": "egfr", "op": "not_in", "value": [10.0, 20.0]}, snap).outcome == PredicateOutcome.TRUE
    assert evaluate_predicate({"fact": "egfr", "op": "exists"}, snap).outcome == PredicateOutcome.TRUE

    # Combinators: all, any, not
    combo = {
        "all": [
            {"fact": "egfr", "op": ">=", "value": 20},
            {"any": [{"fact": "hba1c", "op": ">", "value": 8.0}, {"not": {"fact": "hba1c", "op": "<", "value": 6.5}}]},
        ]
    }
    res = evaluate_predicate(combo, snap)
    assert res.outcome == PredicateOutcome.TRUE
    assert res.interpreter_version == PREDICATE_INTERPRETER_VERSION
    assert set(res.facts_used) == {"egfr", "hba1c"}


def test_missing_and_stale_facts_produce_unknown_not_false() -> None:
    snap = _snapshot(
        egfr=SnapshotFact(code="egfr", status=FactStatus.STALE_VALUE, canonical_value=45.0),
    )
    res_missing = evaluate_predicate({"fact": "hba1c", "op": ">=", "value": 7.0}, snap)
    assert res_missing.outcome == PredicateOutcome.UNKNOWN
    assert res_missing.missing_facts == ["hba1c"]
    assert res_missing.unknown_reasons["hba1c"] == "MISSING_VALUE"

    res_stale = evaluate_predicate({"fact": "egfr", "op": ">=", "value": 20.0}, snap)
    assert res_stale.outcome == PredicateOutcome.UNKNOWN
    assert res_stale.unknown_reasons["egfr"] == "STALE_VALUE"


def test_malformed_predicates_rejected() -> None:
    for bad in [
        {},
        {"all": []},
        {"any": "not_a_list"},
        {"fact": "   ", "op": ">=", "value": 10},
        {"fact": "egfr", "op": "eval_injection", "value": 10},
        {"fact": "egfr", "op": ">=", "value": "not_a_number"},
        {"fact": "egfr", "op": "in", "value": 45},
    ]:
        with pytest.raises(ValueError):
            validate_predicate(bad)


def test_deterministic_repeatability() -> None:
    snap = _snapshot(egfr=_valid_fact("egfr", 45.0))
    pred = {"fact": "egfr", "op": ">=", "value": 20.0}
    r1 = evaluate_predicate(pred, snap)
    r2 = evaluate_predicate(pred, snap)
    assert r1 == r2


def test_temporal_predicates_and_missing_observed_at() -> None:
    assessed = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
    snap = PatientSnapshot(
        patient_id=uuid.uuid4(),
        assessed_as_of=assessed,
        facts={
            "egfr": SnapshotFact(
                code="egfr",
                status=FactStatus.VALID,
                canonical_value=45.0,
                canonical_unit="mL/min/1.73m2",
                observed_at=assessed - timedelta(days=30),
            ),
            "hba1c": SnapshotFact(
                code="hba1c",
                status=FactStatus.VALID,
                canonical_value=7.2,
                canonical_unit="%",
                observed_at=None,
            ),
        },
    )
    assert evaluate_predicate({"fact": "egfr", "op": "age_days_le", "value": 90}, snap).outcome == PredicateOutcome.TRUE
    assert evaluate_predicate({"fact": "egfr", "op": "age_days_ge", "value": 60}, snap).outcome == PredicateOutcome.FALSE

    res_no_ts = evaluate_predicate({"fact": "hba1c", "op": "age_days_le", "value": 90}, snap)
    assert res_no_ts.outcome == PredicateOutcome.UNKNOWN
    assert res_no_ts.unknown_reasons["hba1c"] == "MISSING_OBSERVED_AT"


def test_undeclared_facts_and_conflicting_node_keys_rejected() -> None:
    with pytest.raises(ValueError, match="required_facts"):
        validate_predicate(
            {"fact": "hba1c", "op": ">=", "value": 7.0},
            required_facts=["egfr"],
        )

    for bad in [
        {"all": [{"fact": "egfr", "op": ">=", "value": 20}], "any": [{"fact": "egfr", "op": "<", "value": 10}]},
        {"all": [{"fact": "egfr", "op": ">=", "value": 20}], "fact": "egfr"},
        {"fact": "egfr", "op": ">=", "value": 20, "extra": "bad"},
        {"fact": "egfr", "op": "age_days_le", "value": -5},
        {"fact": "egfr", "op": ">=", "value": True},
    ]:
        with pytest.raises(ValueError):
            validate_predicate(bad)


def test_missing_data_policy_and_validity_window() -> None:
    assessed = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
    snap = PatientSnapshot(
        patient_id=uuid.uuid4(),
        assessed_as_of=assessed,
        facts={
            "egfr": SnapshotFact(
                code="egfr",
                status=FactStatus.VALID,
                canonical_value=45.0,
                canonical_unit="mL/min/1.73m2",
                valid_from=assessed - timedelta(days=30),
                valid_to=assessed - timedelta(days=1),  # expired
            ),
        },
    )
    res_expired = evaluate_predicate({"fact": "egfr", "op": ">=", "value": 20}, snap)
    assert res_expired.outcome == PredicateOutcome.UNKNOWN
    assert res_expired.unknown_reasons["egfr"] == "OUTSIDE_VALIDITY_WINDOW"

    res_policy = evaluate_predicate(
        {"fact": "hba1c", "op": ">=", "value": 7.0},
        snap,
        missing_data_policy={"hba1c": "INSUFFICIENT_CONTEXT"},
    )
    assert res_policy.outcome == PredicateOutcome.UNKNOWN
    assert res_policy.unknown_reasons["hba1c"] == "INSUFFICIENT_CONTEXT"

    # Omitted policy defaults to MISSING_VALUE
    res_default = evaluate_predicate({"fact": "hba1c", "op": ">=", "value": 7.0}, snap)
    assert res_default.unknown_reasons["hba1c"] == "MISSING_VALUE"

    # Empty required_facts=[] must not bypass undeclared fact check
    with pytest.raises(ValueError, match="required_facts"):
        validate_predicate({"fact": "egfr", "op": ">=", "value": 20}, required_facts=[])


def test_validity_window_exact_boundaries_and_absent_timestamps() -> None:
    assessed = datetime(2026, 12, 15, 12, 0, 0, tzinfo=timezone.utc)
    vf = assessed - timedelta(days=10)
    vt = assessed + timedelta(days=10)

    # Exactly at valid_from
    snap_at_start = PatientSnapshot(
        patient_id=uuid.uuid4(),
        assessed_as_of=vf,
        facts={"egfr": SnapshotFact(code="egfr", status=FactStatus.VALID, canonical_value=45.0, valid_from=vf, valid_to=vt)},
    )
    assert evaluate_predicate({"fact": "egfr", "op": ">=", "value": 20}, snap_at_start).outcome == PredicateOutcome.TRUE

    # Exactly at valid_to
    snap_at_end = PatientSnapshot(
        patient_id=uuid.uuid4(),
        assessed_as_of=vt,
        facts={"egfr": SnapshotFact(code="egfr", status=FactStatus.VALID, canonical_value=45.0, valid_from=vf, valid_to=vt)},
    )
    assert evaluate_predicate({"fact": "egfr", "op": ">=", "value": 20}, snap_at_end).outcome == PredicateOutcome.TRUE

    # 1 second before valid_from -> UNKNOWN
    snap_before = PatientSnapshot(
        patient_id=uuid.uuid4(),
        assessed_as_of=vf - timedelta(seconds=1),
        facts={"egfr": SnapshotFact(code="egfr", status=FactStatus.VALID, canonical_value=45.0, valid_from=vf, valid_to=vt)},
    )
    assert evaluate_predicate({"fact": "egfr", "op": ">=", "value": 20}, snap_before).outcome == PredicateOutcome.UNKNOWN

    # Absent valid_from / valid_to -> evaluates normally
    snap_no_window = _snapshot(egfr=_valid_fact("egfr", 45.0))
    assert evaluate_predicate({"fact": "egfr", "op": ">=", "value": 20}, snap_no_window).outcome == PredicateOutcome.TRUE
