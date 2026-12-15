import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.domain.guidelines.seed import seed_guideline_sources
from app.domain.recommendations.schemas import ReviewStatus
from app.domain.recommendations.workflow import (
    import_candidate_ros,
    transition_ro_review_status,
)
from app.main import app
from app.persistence.database import get_engine
from app.persistence.models.recommendation import RecommendationObjectRecord

client = TestClient(app)


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL applicability API tests.",
)
def test_applicability_api_evaluate_block_batch_and_replay() -> None:
    engine = get_engine()
    ro_id = f"RO-APP-{uuid.uuid4().hex[:6]}"
    draft_id = f"RO-DRF-{uuid.uuid4().hex[:6]}"

    with Session(engine) as session:
        seed_guideline_sources(session)
        imported = import_candidate_ros(
            session,
            [
                {
                    "ro_id": ro_id,
                    "guideline_id": "G01",
                    "guideline_version_year": 2024,
                    "source_span": {
                        "section": "Ch 3",
                        "pdf_page": 45,
                        "source_span_text": "Initiate SGLT2i if eGFR >= 20.",
                    },
                    "original_text": "Initiate SGLT2i if eGFR >= 20.",
                    "normalized_statement": "Initiate SGLT2i if eGFR >= 20.",
                    "required_facts": ["egfr"],
                    "predicate_logic": {"fact": "egfr", "op": ">=", "value": 20.0},
                },
                {
                    "ro_id": draft_id,
                    "guideline_id": "G01",
                    "guideline_version_year": 2024,
                    "source_span": {
                        "section": "Ch 3",
                        "pdf_page": 46,
                        "source_span_text": "Draft RO.",
                    },
                    "original_text": "Draft RO.",
                    "normalized_statement": "Draft RO.",
                    "required_facts": ["egfr"],
                    "predicate_logic": {"fact": "egfr", "op": ">=", "value": 20.0},
                },
            ],
        )
        approved_vid = imported[0].ro_version_id
        draft_vid = imported[1].ro_version_id
        transition_ro_review_status(session, approved_vid, ReviewStatus.REVIEWED, "rev1", "clinician")
        transition_ro_review_status(session, approved_vid, ReviewStatus.APPROVED, "rev2", "lead")

    # Create patient, assessment, and observation
    p_resp = client.post("/api/v1/patients", json={"pseudonym_id": f"SYN-APP-{uuid.uuid4().hex[:6]}"})
    assert p_resp.status_code == 201
    patient_id = p_resp.json()["id"]

    t0 = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    a_resp = client.post(f"/api/v1/patients/{patient_id}/assessments", json={"assessed_as_of": t0.isoformat()})
    assert a_resp.status_code == 201
    assessment_id = a_resp.json()["id"]

    obs_resp = client.post(
        f"/api/v1/patients/{patient_id}/observations",
        json={
            "code": "egfr",
            "name": "Estimated GFR",
            "value": 45.0,
            "unit": "mL/min/1.73m2",
            "observed_at": (t0 - timedelta(days=5)).isoformat(),
            "recorded_at": (t0 - timedelta(days=5)).isoformat(),
            "source": "synthetic_lab",
            "provenance": "generator_v1",
        },
    )
    assert obs_resp.status_code == 201

    # 1. Single evaluation succeeds and persists
    eval_resp = client.post(
        "/api/v1/applicability/evaluate",
        json={
            "patient_id": patient_id,
            "assessment_id": assessment_id,
            "ro_version_id": approved_vid,
        },
    )
    assert eval_resp.status_code == 201
    body = eval_resp.json()
    assert body["label"] == "APPLICABLE"
    assert body["ro_version_id"] == approved_vid
    assert body["facts_used"] == ["egfr"]
    assert "facts" in body["snapshot_payload"]

    # 2. Replay via GET /evaluations/{id}
    replay_resp = client.get(f"/api/v1/applicability/evaluations/{body['id']}")
    assert replay_resp.status_code == 200
    assert replay_resp.json()["id"] == body["id"]
    assert replay_resp.json()["snapshot_payload"] == body["snapshot_payload"]

    # 3. Blocked DRAFT RO returns 422 RO_NOT_EXECUTABLE
    blocked_resp = client.post(
        "/api/v1/applicability/evaluate",
        json={
            "patient_id": patient_id,
            "assessment_id": assessment_id,
            "ro_version_id": draft_vid,
        },
    )
    assert blocked_resp.status_code == 422
    assert blocked_resp.json()["error"]["code"] == "RO_NOT_EXECUTABLE"

    # 4. Batch evaluation succeeds and >50 batch size is rejected
    batch_resp = client.post(
        "/api/v1/applicability/evaluate-batch",
        json={
            "patient_id": patient_id,
            "assessment_id": assessment_id,
            "ro_version_ids": [approved_vid],
        },
    )
    assert batch_resp.status_code == 201
    assert len(batch_resp.json()) == 1

    oversized_resp = client.post(
        "/api/v1/applicability/evaluate-batch",
        json={
            "patient_id": patient_id,
            "assessment_id": assessment_id,
            "ro_version_ids": [approved_vid] * 51,
        },
    )
    assert oversized_resp.status_code == 422

    # Cleanup evaluations, patient, and ROs
    from app.domain.applicability.evaluator import evaluate_applicability
    from app.domain.facts.snapshot import PatientSnapshot
    from app.domain.recommendations.schemas import RecommendationObject
    from app.persistence.models.patient import Patient

    # 5. Replay independence: adding a new observation does not alter persisted evaluation or replay
    client.post(
        f"/api/v1/patients/{patient_id}/observations",
        json={
            "code": "egfr",
            "name": "Estimated GFR",
            "value": 10.0,
            "unit": "mL/min/1.73m2",
            "observed_at": t0.isoformat(),
            "recorded_at": t0.isoformat(),
            "source": "synthetic_lab",
            "provenance": "generator_v2",
        },
    )
    replayed = client.get(f"/api/v1/applicability/evaluations/{body['id']}").json()
    assert replayed["label"] == "APPLICABLE"
    with Session(engine) as session:
        ro_rec = session.get(RecommendationObjectRecord, approved_vid)
        re_eval = evaluate_applicability(
            RecommendationObject.model_validate(ro_rec.payload),
            PatientSnapshot.model_validate(replayed["snapshot_payload"]),
        )
        assert re_eval.label.value == replayed["label"]
        assert re_eval.facts_used == replayed["facts_used"]

    # 6. Batch boundary tests: 0 (422), duplicate (422), >50 (422), missing RO (404)
    assert client.post(
        "/api/v1/applicability/evaluate-batch",
        json={"patient_id": patient_id, "assessment_id": assessment_id, "ro_version_ids": []},
    ).status_code == 422
    assert client.post(
        "/api/v1/applicability/evaluate-batch",
        json={"patient_id": patient_id, "assessment_id": assessment_id, "ro_version_ids": [approved_vid, "NONEXISTENT-RO"]},
    ).status_code == 404
    # Duplicate ro_version_ids in batch rejected with 422
    assert client.post(
        "/api/v1/applicability/evaluate-batch",
        json={"patient_id": patient_id, "assessment_id": assessment_id, "ro_version_ids": [approved_vid, approved_vid]},
    ).status_code == 422

    # 7. Newer RO version for same ro_id does not alter replay of v1
    with Session(engine) as session:
        v2_imported = import_candidate_ros(
            session,
            [
                {
                    "ro_id": ro_id,
                    "guideline_id": "G01",
                    "guideline_version_year": 2024,
                    "source_span": {"section": "Ch 3", "pdf_page": 45, "source_span_text": "eGFR >= 60."},
                    "original_text": "Initiate if eGFR >= 60.",
                    "normalized_statement": "Initiate if eGFR >= 60.",
                    "required_facts": ["egfr"],
                    "predicate_logic": {"fact": "egfr", "op": ">=", "value": 60.0},
                }
            ],
        )
        v2_vid = v2_imported[0].ro_version_id
        replayed_after_v2 = client.get(f"/api/v1/applicability/evaluations/{body['id']}").json()
        assert replayed_after_v2["ro_version_id"] == approved_vid
        assert replayed_after_v2["label"] == "APPLICABLE"
        v2_obj = session.get(RecommendationObjectRecord, v2_vid)
        if v2_obj:
            session.delete(v2_obj)
            session.commit()

    with Session(engine) as session:
        p = session.get(Patient, uuid.UUID(patient_id))
        if p:
            session.delete(p)
            session.flush()
        for vid in (approved_vid, draft_vid):
            obj = session.get(RecommendationObjectRecord, vid)
            if obj:
                session.delete(obj)
        session.commit()
