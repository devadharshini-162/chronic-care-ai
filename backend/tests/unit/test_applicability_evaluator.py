import uuid
from datetime import datetime, timezone

import pytest

from app.domain.applicability.evaluator import (
    ApplicabilityLabel,
    evaluate_applicability,
)
from app.domain.facts.snapshot import FactStatus, PatientSnapshot, SnapshotFact
from app.domain.guidelines.schemas import FrozenGuidelineId
from app.domain.recommendations.schemas import (
    RecommendationObject,
    ReviewStatus,
    SourceSpan,
)


def _approved_ro() -> RecommendationObject:
    return RecommendationObject(
        ro_id="RO-G01-010",
        guideline_id=FrozenGuidelineId.G01,
        guideline_version_year=2024,
        source_span=SourceSpan(
            section="Chapter 3",
            pdf_page=45,
            printed_page="S160",
            source_span_text="Initiate SGLT2i when eGFR >= 20 and HbA1c >= 6.5%.",
        ),
        original_text="Initiate SGLT2i when eGFR >= 20 and HbA1c >= 6.5%.",
        normalized_statement="Initiate SGLT2i if eGFR >= 20 and HbA1c >= 6.5%.",
        required_facts=["egfr", "hba1c"],
        predicate_logic={
            "all": [
                {"fact": "egfr", "op": ">=", "value": 20.0},
                {"fact": "hba1c", "op": ">=", "value": 6.5},
            ]
        },
        missing_data_policy={"hba1c": "INSUFFICIENT_CONTEXT"},
        review_status=ReviewStatus.APPROVED,
    )


def _snap(**facts: SnapshotFact) -> PatientSnapshot:
    return PatientSnapshot(
        patient_id=uuid.uuid4(),
        assessed_as_of=datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc),
        facts=facts,
    )


def _fact(code: str, value: float | None, status: FactStatus = FactStatus.VALID) -> SnapshotFact:
    return SnapshotFact(
        code=code,
        status=status,
        canonical_value=value,
        canonical_unit="unit",
    )


@pytest.mark.parametrize(
    ("facts", "expected_label", "expected_reason"),
    [
        # Positive
        ({"egfr": _fact("egfr", 45.0), "hba1c": _fact("hba1c", 7.5)}, ApplicabilityLabel.APPLICABLE, None),
        # Boundary (exact threshold)
        ({"egfr": _fact("egfr", 20.0), "hba1c": _fact("hba1c", 6.5)}, ApplicabilityLabel.APPLICABLE, None),
        # Negative
        ({"egfr": _fact("egfr", 15.0), "hba1c": _fact("hba1c", 7.5)}, ApplicabilityLabel.NOT_APPLICABLE, None),
        # Missing (egfr -> MISSING_VALUE)
        ({"hba1c": _fact("hba1c", 7.5)}, ApplicabilityLabel.UNKNOWN, "MISSING_VALUE"),
        # Insufficient context (hba1c missing -> INSUFFICIENT_CONTEXT per RO policy)
        ({"egfr": _fact("egfr", 45.0)}, ApplicabilityLabel.UNKNOWN, "INSUFFICIENT_CONTEXT"),
        # Stale
        ({"egfr": _fact("egfr", 45.0, FactStatus.STALE_VALUE), "hba1c": _fact("hba1c", 7.5)}, ApplicabilityLabel.UNKNOWN, "STALE_VALUE"),
        # Conflicting
        ({"egfr": _fact("egfr", None, FactStatus.CONFLICTING_VALUES), "hba1c": _fact("hba1c", 7.5)}, ApplicabilityLabel.UNKNOWN, "CONFLICTING_VALUES"),
        # Ambiguous unit
        ({"egfr": _fact("egfr", None, FactStatus.AMBIGUOUS_UNIT), "hba1c": _fact("hba1c", 7.5)}, ApplicabilityLabel.UNKNOWN, "AMBIGUOUS_UNIT"),
        # Precedence: AMBIGUOUS_UNIT beats STALE_VALUE
        ({"egfr": _fact("egfr", None, FactStatus.AMBIGUOUS_UNIT), "hba1c": _fact("hba1c", 7.5, FactStatus.STALE_VALUE)}, ApplicabilityLabel.UNKNOWN, "AMBIGUOUS_UNIT"),
    ],
)
def test_applicability_evaluator_table(
    facts: dict[str, SnapshotFact],
    expected_label: ApplicabilityLabel,
    expected_reason: str | None,
) -> None:
    ro = _approved_ro()
    res = evaluate_applicability(ro, _snap(**facts))
    assert res.label == expected_label
    assert res.primary_unknown_reason == expected_reason
    assert res.ro_version_id == ro.ro_version_id
    assert len(res.trace) >= 2


def test_not_applicable_not_overridden_by_unknown_and_protocol_reason_mapping() -> None:
    ro = _approved_ro()
    # eGFR=15.0 (FALSE) + hba1c missing (UNKNOWN) in an 'all' predicate -> NOT_APPLICABLE
    res_false = evaluate_applicability(ro, _snap(egfr=_fact("egfr", 15.0)))
    assert res_false.label == ApplicabilityLabel.NOT_APPLICABLE
    assert res_false.primary_unknown_reason is None

    # OUTSIDE_VALIDITY_WINDOW maps to protocol STALE_VALUE
    assessed = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    expired_egfr = SnapshotFact(
        code="egfr",
        status=FactStatus.VALID,
        canonical_value=45.0,
        canonical_unit="mL/min/1.73m2",
        valid_to=datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc),
    )
    res_window = evaluate_applicability(
        ro,
        PatientSnapshot(
            patient_id=uuid.uuid4(),
            assessed_as_of=assessed,
            facts={"egfr": expired_egfr, "hba1c": _fact("hba1c", 7.5)},
        ),
    )
    assert res_window.label == ApplicabilityLabel.UNKNOWN
    assert res_window.primary_unknown_reason == "STALE_VALUE"
    assert res_window.unknown_reasons["egfr"] == "STALE_VALUE"


def test_nested_precedence_and_deterministic_repeatability() -> None:
    ro = RecommendationObject(
        ro_id="RO-G01-011",
        guideline_id=FrozenGuidelineId.G01,
        guideline_version_year=2024,
        source_span=SourceSpan(
            section="Chapter 3",
            pdf_page=45,
            source_span_text="Nested predicate test.",
        ),
        original_text="Nested predicate test.",
        normalized_statement="Nested predicate test.",
        required_facts=["egfr", "hba1c", "sbp"],
        predicate_logic={
            "all": [
                {"any": [{"fact": "egfr", "op": ">=", "value": 20}, {"not": {"fact": "hba1c", "op": "<", "value": 6.5}}]},
                {"fact": "sbp", "op": ">=", "value": 130},
            ]
        },
        review_status=ReviewStatus.APPROVED,
    )
    snap = _snap(
        egfr=_fact("egfr", None, FactStatus.CONFLICTING_VALUES),
        hba1c=_fact("hba1c", 7.0, FactStatus.STALE_VALUE),
        # sbp missing -> MISSING_VALUE
    )
    r1 = evaluate_applicability(ro, snap)
    r2 = evaluate_applicability(ro, snap)
    assert r1 == r2
    assert r1.label == ApplicabilityLabel.UNKNOWN
    # CONFLICTING_VALUES beats STALE_VALUE and MISSING_VALUE
    assert r1.primary_unknown_reason == "CONFLICTING_VALUES"
    allowed = {"AMBIGUOUS_UNIT", "CONFLICTING_VALUES", "STALE_VALUE", "MISSING_VALUE", "INSUFFICIENT_CONTEXT"}
    assert set(r1.unknown_reasons.values()).issubset(allowed)
