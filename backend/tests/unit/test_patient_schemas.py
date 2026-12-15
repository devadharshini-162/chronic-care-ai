import uuid
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.domain.patients.schemas import (
    AssessmentCreate,
    ObservationCreate,
    PatientCreate,
    ValidityStatus,
)


def test_patient_create_valid_and_blank() -> None:
    p = PatientCreate(pseudonym_id="  SYN-0001  ")
    assert p.pseudonym_id == "SYN-0001"

    with pytest.raises(ValidationError):
        PatientCreate(pseudonym_id="   ")


def test_assessment_create_requires_tz_aware() -> None:
    pid = uuid.uuid4()
    a = AssessmentCreate(patient_id=pid, assessed_as_of=datetime.now(timezone.utc))
    assert a.patient_id == pid

    with pytest.raises(ValidationError):
        AssessmentCreate(patient_id=pid, assessed_as_of=datetime(2026, 12, 15, 12, 0))


def test_observation_create_validation() -> None:
    pid = uuid.uuid4()
    now = datetime.now(timezone.utc)
    obs = ObservationCreate(
        patient_id=pid,
        code="egfr",
        name="Estimated GFR",
        value=52.0,
        unit="mL/min/1.73m2",
        observed_at=now,
        recorded_at=now,
        source="synthetic_lab",
        provenance="generator_v1",
        validity_status=ValidityStatus.VALID,
    )
    assert obs.code == "egfr"
    assert obs.value == 52.0

    # Naive datetime rejected
    with pytest.raises(ValidationError):
        ObservationCreate(
            patient_id=pid,
            code="egfr",
            name="Estimated GFR",
            value=52.0,
            unit="mL/min/1.73m2",
            observed_at=datetime(2026, 12, 15),
            recorded_at=now,
            source="synthetic_lab",
            provenance="generator_v1",
        )

    # Non-finite value rejected
    with pytest.raises(ValidationError):
        ObservationCreate(
            patient_id=pid,
            code="egfr",
            name="Estimated GFR",
            value=float("nan"),
            unit="mL/min/1.73m2",
            observed_at=now,
            recorded_at=now,
            source="synthetic_lab",
            provenance="generator_v1",
        )

    # Blank unit rejected
    with pytest.raises(ValidationError):
        ObservationCreate(
            patient_id=pid,
            code="egfr",
            name="Estimated GFR",
            value=52.0,
            unit="   ",
            observed_at=now,
            recorded_at=now,
            source="synthetic_lab",
            provenance="generator_v1",
        )
