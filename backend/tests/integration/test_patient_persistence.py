import os
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.persistence.database import get_engine
from app.persistence.models.patient import Assessment, Patient, PatientObservation


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL integration tests.",
)
def test_patient_assessment_observation_persistence_and_constraints() -> None:
    engine = get_engine()
    pseudonym = f"SYN-{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc)

    with Session(engine) as session:
        patient = Patient(pseudonym_id=pseudonym)
        session.add(patient)
        session.flush()

        assessment = Assessment(patient_id=patient.id, assessed_as_of=now)
        obs = PatientObservation(
            patient_id=patient.id,
            code="hba1c",
            name="Hemoglobin A1c",
            value=7.4,
            unit="%",
            observed_at=now,
            recorded_at=now,
            source="synthetic_lab",
            provenance="generator_v1",
            validity_status="VALID",
        )
        session.add_all([assessment, obs])
        session.commit()

        # Duplicate pseudonym_id must fail
        dup = Patient(pseudonym_id=pseudonym)
        session.add(dup)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        # Invalid validity_status must fail check constraint
        bad_obs = PatientObservation(
            patient_id=patient.id,
            code="hba1c",
            name="Hemoglobin A1c",
            value=7.4,
            unit="%",
            observed_at=now,
            recorded_at=now,
            source="synthetic_lab",
            provenance="generator_v1",
            validity_status="BOGUS",
        )
        session.add(bad_obs)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        # Cleanup
        session.delete(patient)
        session.commit()
