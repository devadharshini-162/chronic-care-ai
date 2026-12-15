import uuid
from datetime import datetime, timedelta, timezone

from hypothesis import given, settings
from hypothesis import strategies as st

from app.domain.applicability.evaluator import (
    ApplicabilityLabel,
    evaluate_applicability,
)
from app.domain.facts.snapshot import build_as_of_snapshot
from app.domain.guidelines.schemas import FrozenGuidelineId
from app.domain.recommendations.schemas import (
    RecommendationObject,
    ReviewStatus,
    SourceSpan,
)
from app.persistence.models.patient import PatientObservation

ASSESSED_AT = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)


def _ro_egfr_20() -> RecommendationObject:
    return RecommendationObject(
        ro_id="RO-META-001",
        guideline_id=FrozenGuidelineId.G01,
        guideline_version_year=2024,
        source_span=SourceSpan(
            section="Ch 3",
            pdf_page=45,
            source_span_text="Initiate SGLT2i if eGFR >= 20 mL/min/1.73m2.",
        ),
        original_text="Initiate SGLT2i if eGFR >= 20 mL/min/1.73m2.",
        normalized_statement="Initiate SGLT2i if eGFR >= 20 mL/min/1.73m2.",
        required_facts=["egfr"],
        predicate_logic={"fact": "egfr", "op": ">=", "value": 20.0},
        review_status=ReviewStatus.APPROVED,
    )


def _obs(
    pid: uuid.UUID,
    code: str,
    value: float,
    unit: str,
    observed_at: datetime,
    validity_status: str = "VALID",
) -> PatientObservation:
    return PatientObservation(
        id=uuid.uuid4(),
        patient_id=pid,
        code=code,
        name=code.upper(),
        value=value,
        unit=unit,
        observed_at=observed_at,
        recorded_at=observed_at,
        source="synthetic_lab",
        provenance="metamorphic_test",
        validity_status=validity_status,
    )


@given(
    egfr=st.floats(min_value=1.0, max_value=150.0, allow_nan=False, allow_infinity=False),
    irrelevant_bmi=st.floats(min_value=12.0, max_value=60.0, allow_nan=False, allow_infinity=False),
    irrelevant_k=st.floats(min_value=2.0, max_value=7.0, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=30)
def test_metamorphic_irrelevant_facts_do_not_change_result(
    egfr: float, irrelevant_bmi: float, irrelevant_k: float
) -> None:
    pid = uuid.uuid4()
    ro = _ro_egfr_20()
    base_obs = [_obs(pid, "egfr", egfr, "mL/min/1.73m2", ASSESSED_AT - timedelta(days=5))]
    extra_obs = base_obs + [
        _obs(pid, "bmi", irrelevant_bmi, "kg/m2", ASSESSED_AT - timedelta(days=5)),
        _obs(pid, "potassium", irrelevant_k, "mmol/L", ASSESSED_AT - timedelta(days=5)),
    ]
    res_base = evaluate_applicability(ro, build_as_of_snapshot(pid, ASSESSED_AT, base_obs))
    res_extra = evaluate_applicability(ro, build_as_of_snapshot(pid, ASSESSED_AT, extra_obs))
    assert res_base.label == res_extra.label
    assert res_base.facts_used == res_extra.facts_used
    assert res_base.primary_unknown_reason == res_extra.primary_unknown_reason


@given(
    egfr=st.floats(min_value=1.0, max_value=150.0, allow_nan=False, allow_infinity=False),
    future_egfr=st.floats(min_value=1.0, max_value=150.0, allow_nan=False, allow_infinity=False),
    future_days=st.integers(min_value=1, max_value=365),
)
@settings(max_examples=30)
def test_metamorphic_future_facts_do_not_affect_earlier_assessment(
    egfr: float, future_egfr: float, future_days: int
) -> None:
    pid = uuid.uuid4()
    ro = _ro_egfr_20()
    base_obs = [_obs(pid, "egfr", egfr, "mL/min/1.73m2", ASSESSED_AT - timedelta(days=5))]
    with_future = base_obs + [
        _obs(pid, "egfr", future_egfr, "mL/min/1.73m2", ASSESSED_AT + timedelta(days=future_days))
    ]
    res_base = evaluate_applicability(ro, build_as_of_snapshot(pid, ASSESSED_AT, base_obs))
    res_future = evaluate_applicability(ro, build_as_of_snapshot(pid, ASSESSED_AT, with_future))
    assert res_base.label == res_future.label


@given(egfr=st.floats(min_value=1.0, max_value=150.0, allow_nan=False, allow_infinity=False))
@settings(max_examples=20)
def test_metamorphic_missing_or_stale_required_fact_produces_unknown(egfr: float) -> None:
    pid = uuid.uuid4()
    ro = _ro_egfr_20()

    res_missing = evaluate_applicability(ro, build_as_of_snapshot(pid, ASSESSED_AT, []))
    assert res_missing.label == ApplicabilityLabel.UNKNOWN
    assert res_missing.primary_unknown_reason == "MISSING_VALUE"

    stale_obs = [_obs(pid, "egfr", egfr, "mL/min/1.73m2", ASSESSED_AT - timedelta(days=365))]
    res_stale = evaluate_applicability(ro, build_as_of_snapshot(pid, ASSESSED_AT, stale_obs, max_age_days=180))
    assert res_stale.label == ApplicabilityLabel.UNKNOWN
    assert res_stale.primary_unknown_reason == "STALE_VALUE"


@given(hba1c_ifcc=st.floats(min_value=20.0, max_value=120.0, allow_nan=False, allow_infinity=False))
@settings(max_examples=20)
def test_metamorphic_equivalent_units_produce_equivalent_results(hba1c_ifcc: float) -> None:
    pid = uuid.uuid4()
    ro = RecommendationObject(
        ro_id="RO-META-002",
        guideline_id=FrozenGuidelineId.G04,
        guideline_version_year=2022,
        source_span=SourceSpan(section="Ch 2", pdf_page=10, source_span_text="HbA1c >= 7.0%"),
        original_text="HbA1c >= 7.0%",
        normalized_statement="HbA1c >= 7.0%",
        required_facts=["hba1c"],
        predicate_logic={"fact": "hba1c", "op": ">=", "value": 7.0},
        review_status=ReviewStatus.APPROVED,
    )
    ngsp_pct = round(0.09148 * hba1c_ifcc + 2.152, 6)
    obs_ifcc = [_obs(pid, "hba1c", hba1c_ifcc, "mmol/mol", ASSESSED_AT - timedelta(days=5))]
    obs_ngsp = [_obs(pid, "hba1c", ngsp_pct, "%", ASSESSED_AT - timedelta(days=5))]

    res_ifcc = evaluate_applicability(ro, build_as_of_snapshot(pid, ASSESSED_AT, obs_ifcc))
    res_ngsp = evaluate_applicability(ro, build_as_of_snapshot(pid, ASSESSED_AT, obs_ngsp))
    assert res_ifcc.label == res_ngsp.label
