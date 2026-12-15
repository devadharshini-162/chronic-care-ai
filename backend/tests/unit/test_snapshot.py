import uuid
from datetime import datetime, timedelta, timezone

from app.domain.facts.snapshot import FactStatus, build_as_of_snapshot
from app.persistence.models.patient import PatientObservation


def _make_obs(
    patient_id: uuid.UUID,
    code: str,
    value: float,
    unit: str,
    observed_at: datetime,
    validity_status: str = "VALID",
) -> PatientObservation:
    return PatientObservation(
        id=uuid.uuid4(),
        patient_id=patient_id,
        code=code,
        name=code.upper(),
        value=value,
        unit=unit,
        observed_at=observed_at,
        recorded_at=observed_at,
        source="synthetic_lab",
        provenance="generator_v1",
        validity_status=validity_status,
    )


def test_snapshot_excludes_future_and_preserves_original_data() -> None:
    pid = uuid.uuid4()
    t0 = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
    obs = [
        _make_obs(pid, "hba1c", 53.0, "mmol/mol", t0 - timedelta(days=10)),
        _make_obs(pid, "egfr", 55.0, "mL/min/1.73m2", t0 + timedelta(days=1)),  # future
    ]
    snap = build_as_of_snapshot(pid, t0, obs)
    assert snap.excluded_future_count == 1
    assert "egfr" not in snap.facts
    assert snap.facts["hba1c"].status == FactStatus.VALID
    assert snap.facts["hba1c"].original_value == 53.0
    assert snap.facts["hba1c"].original_unit == "mmol/mol"
    assert snap.facts["hba1c"].canonical_unit == "%"


def test_snapshot_detects_stale_and_conflicting_values() -> None:
    pid = uuid.uuid4()
    t0 = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
    obs = [
        _make_obs(pid, "egfr", 50.0, "mL/min/1.73m2", t0 - timedelta(days=200)),  # stale
        _make_obs(pid, "sbp", 130.0, "mmHg", t0 - timedelta(days=5)),
        _make_obs(pid, "sbp", 145.0, "mmHg", t0 - timedelta(days=5)),  # conflicting
    ]
    snap = build_as_of_snapshot(pid, t0, obs, max_age_days=180)
    assert snap.facts["egfr"].status == FactStatus.STALE_VALUE
    assert snap.facts["sbp"].status == FactStatus.CONFLICTING_VALUES
    assert snap.facts["sbp"].canonical_value is None
