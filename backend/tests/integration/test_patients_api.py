import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL API integration tests.",
)
def test_patient_assessment_and_observation_api_flow() -> None:
    pseudonym = f"SYN-API-{uuid.uuid4().hex[:8]}"

    # 1. Create patient
    resp = client.post("/api/v1/patients", json={"pseudonym_id": pseudonym})
    assert resp.status_code == 201
    patient = resp.json()
    patient_id = patient["id"]
    assert patient["pseudonym_id"] == pseudonym

    # 2. Duplicate patient returns 409
    dup_resp = client.post("/api/v1/patients", json={"pseudonym_id": pseudonym})
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "DUPLICATE_PATIENT"

    # 3. Get patient
    get_resp = client.get(f"/api/v1/patients/{patient_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == patient_id

    # 4. Missing patient returns 404
    missing_id = str(uuid.uuid4())
    assert client.get(f"/api/v1/patients/{missing_id}").status_code == 404

    # 5. Create assessment at t0
    t0 = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    a_resp = client.post(
        f"/api/v1/patients/{patient_id}/assessments",
        json={"assessed_as_of": t0.isoformat()},
    )
    assert a_resp.status_code == 201
    assessment_id = a_resp.json()["id"]

    # 6. Add two observations: one before t0, one after t0
    obs_before = {
        "code": "egfr",
        "name": "Estimated GFR",
        "value": 54.0,
        "unit": "mL/min/1.73m2",
        "observed_at": (t0 - timedelta(days=2)).isoformat(),
        "recorded_at": (t0 - timedelta(days=2)).isoformat(),
        "source": "synthetic_lab",
        "provenance": "generator_v1",
        "validity_status": "VALID",
    }
    obs_after = {
        "code": "hba1c",
        "name": "Hemoglobin A1c",
        "value": 7.2,
        "unit": "%",
        "observed_at": (t0 + timedelta(days=2)).isoformat(),
        "recorded_at": (t0 + timedelta(days=2)).isoformat(),
        "source": "synthetic_lab",
        "provenance": "generator_v1",
        "validity_status": "VALID",
    }
    assert client.post(f"/api/v1/patients/{patient_id}/observations", json=obs_before).status_code == 201
    assert client.post(f"/api/v1/patients/{patient_id}/observations", json=obs_after).status_code == 201

    # 7. Query observations by assessment_id excludes future observation
    by_assessment = client.get(
        f"/api/v1/patients/{patient_id}/observations",
        params={"assessment_id": assessment_id},
    )
    assert by_assessment.status_code == 200
    items = by_assessment.json()
    assert len(items) == 1
    assert items[0]["code"] == "egfr"

    # 8. Query observations by code
    by_code = client.get(
        f"/api/v1/patients/{patient_id}/observations",
        params={"code": "hba1c"},
    )
    assert by_code.status_code == 200
    assert len(by_code.json()) == 1
    assert by_code.json()[0]["code"] == "hba1c"

    # 9. Invalid observation (naive datetime) returns 422
    bad_obs = {**obs_before, "observed_at": "2026-12-08T12:00:00"}
    assert client.post(f"/api/v1/patients/{patient_id}/observations", json=bad_obs).status_code == 422
