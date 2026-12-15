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
from app.persistence.models.applicability import ApplicabilityEvaluationRecord
from app.persistence.models.patient import Assessment, Patient
from app.persistence.models.recommendation import RecommendationObjectRecord

client = TestClient(app)


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL co-applicability API tests.",
)
def test_co_applicability_api_conflict_replay_and_cross_patient_rejection() -> None:
    engine = get_engine()
    t0 = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    ro_a_id = f"RO-CA-{uuid.uuid4().hex[:6]}"
    ro_b_id = f"RO-CB-{uuid.uuid4().hex[:6]}"

    with Session(engine) as session:
        seed_guideline_sources(session)
        imported = import_candidate_ros(
            session,
            [
                {
                    "ro_id": ro_a_id,
                    "guideline_id": "G03",
                    "guideline_version_year": 2025,
                    "source_span": {"section": "Ch 2", "pdf_page": 10, "source_span_text": "ACEi"},
                    "original_text": "ACEi",
                    "normalized_statement": "ACEi",
                    "required_facts": ["sbp"],
                    "predicate_logic": {"fact": "sbp", "op": ">=", "value": 130.0},
                },
                {
                    "ro_id": ro_b_id,
                    "guideline_id": "G03",
                    "guideline_version_year": 2025,
                    "source_span": {"section": "Ch 2", "pdf_page": 11, "source_span_text": "ARB"},
                    "original_text": "ARB",
                    "normalized_statement": "ARB",
                    "required_facts": ["sbp"],
                    "predicate_logic": {"fact": "sbp", "op": ">=", "value": 130.0},
                },
            ],
        )
        vid_a, vid_b = imported[0].ro_version_id, imported[1].ro_version_id
        for vid in (vid_a, vid_b):
            transition_ro_review_status(session, vid, ReviewStatus.REVIEWED, "r1", "clinician")
            transition_ro_review_status(session, vid, ReviewStatus.APPROVED, "r2", "lead")

        p1 = Patient(pseudonym_id=f"SYN-CA1-{uuid.uuid4().hex[:6]}")
        p2 = Patient(pseudonym_id=f"SYN-CA2-{uuid.uuid4().hex[:6]}")
        session.add_all([p1, p2])
        session.flush()
        a1 = Assessment(patient_id=p1.id, assessed_as_of=t0)
        a1_later = Assessment(patient_id=p1.id, assessed_as_of=t0 + timedelta(days=1))
        a2 = Assessment(patient_id=p2.id, assessed_as_of=t0)
        session.add_all([a1, a1_later, a2])
        session.flush()

        ev_a = ApplicabilityEvaluationRecord(
            patient_id=p1.id, assessment_id=a1.id, ro_id=ro_a_id, ro_version_id=vid_a,
            guideline_id="G03", assessed_as_of=t0, max_age_days=180, interpreter_version="1.0.0",
            label="APPLICABLE", snapshot_payload={},
        )
        ev_b = ApplicabilityEvaluationRecord(
            patient_id=p1.id, assessment_id=a1.id, ro_id=ro_b_id, ro_version_id=vid_b,
            guideline_id="G03", assessed_as_of=t0, max_age_days=180, interpreter_version="1.0.0",
            label="APPLICABLE", snapshot_payload={},
        )
        ev_b_later = ApplicabilityEvaluationRecord(
            patient_id=p1.id, assessment_id=a1_later.id, ro_id=ro_b_id, ro_version_id=vid_b,
            guideline_id="G03", assessed_as_of=t0 + timedelta(days=1), max_age_days=180, interpreter_version="1.0.0",
            label="APPLICABLE", snapshot_payload={},
        )
        ev_p2 = ApplicabilityEvaluationRecord(
            patient_id=p2.id, assessment_id=a2.id, ro_id=ro_b_id, ro_version_id=vid_b,
            guideline_id="G03", assessed_as_of=t0, max_age_days=180, interpreter_version="1.0.0",
            label="APPLICABLE", snapshot_payload={},
        )
        session.add_all([ev_a, ev_b, ev_b_later, ev_p2])
        session.commit()
        ev_a_id, ev_b_id, ev_b_later_id, ev_p2_id = str(ev_a.id), str(ev_b.id), str(ev_b_later.id), str(ev_p2.id)
        p1_id, p2_id = p1.id, p2.id

    rule = {
        "rule_id": "PR-API-1",
        "interaction_class": "CONTRAINDICATED_COMBINATION",
        "ro_a_id": ro_a_id,
        "ro_b_id": ro_b_id,
        "outcome": "CONFLICT",
        "rationale": "Dual RAS blockade is contraindicated.",
        "supporting_evidence": ["G03 2025 BP Guideline"],
        "review_status": "APPROVED",
        "reviewer_id": "lead_clinician",
    }

    # 1. Single-pair CONFLICT evaluation & audit replay
    resp = client.post(
        "/api/v1/co-applicability/evaluate",
        json={"eval_a_id": ev_a_id, "eval_b_id": ev_b_id, "rules": [rule]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["label"] == "CONFLICT"
    assert data["rule_id"] == "PR-API-1"
    assert data["rule_version"] == "1.0.0"
    assert data["supporting_evidence"] == ["G03 2025 BP Guideline"]
    assert len(data["decision_trace"]) == 2
    assert "Clinical conflict" in data["doctor_explanation"]

    replay = client.get(f"/api/v1/co-applicability/evaluations/{data['id']}")
    assert replay.status_code == 200
    assert replay.json()["id"] == data["id"]
    assert replay.json()["rule_version"] == "1.0.0"

    # 1b. UNKNOWN when no rule matches (wording differences alone)
    unk = client.post(
        "/api/v1/co-applicability/evaluate",
        json={"eval_a_id": ev_a_id, "eval_b_id": ev_b_id, "rules": []},
    )
    assert unk.status_code == 201
    assert unk.json()["label"] == "UNKNOWN"
    assert "Wording differences alone" in unk.json()["doctor_explanation"]

    # 2. Cross-patient comparison returns NOT_EVALUATED
    cross = client.post(
        "/api/v1/co-applicability/evaluate",
        json={"eval_a_id": ev_a_id, "eval_b_id": ev_p2_id, "rules": [rule]},
    )
    assert cross.status_code == 201
    assert cross.json()["label"] == "NOT_EVALUATED"
    assert cross.json()["eligible"] is False
    # 2b. Same patient, different assessment time returns NOT_EVALUATED
    diff_time = client.post(
        "/api/v1/co-applicability/evaluate",
        json={"eval_a_id": ev_a_id, "eval_b_id": ev_b_later_id, "rules": [rule]},
    )
    assert diff_time.status_code == 201
    assert diff_time.json()["label"] == "NOT_EVALUATED"

    # 2c. Audit replay preserves original rule_version even after a v2.0.0 rule evaluation
    v2_rule = {**rule, "rule_version": "2.0.0"}
    client.post(
        "/api/v1/co-applicability/evaluate",
        json={"eval_a_id": ev_a_id, "eval_b_id": ev_b_id, "rules": [v2_rule]},
    )
    replay_again = client.get(f"/api/v1/co-applicability/evaluations/{data['id']}").json()
    assert replay_again["rule_version"] == "1.0.0"
    assert replay_again["supporting_evidence"] == ["G03 2025 BP Guideline"]
    assert len(replay_again["decision_trace"]) == 2

    # 3. Batch boundaries (0 -> 422, 1 -> 201, 50 -> 201, 51 -> 422) and mixed eligibility
    assert client.post(
        "/api/v1/co-applicability/evaluate-batch",
        json={"pairs": [], "rules": [rule]},
    ).status_code == 422
    mixed = client.post(
        "/api/v1/co-applicability/evaluate-batch",
        json={
            "pairs": [
                {"eval_a_id": ev_a_id, "eval_b_id": ev_b_id},
                {"eval_a_id": ev_a_id, "eval_b_id": ev_p2_id},
            ],
            "rules": [rule],
        },
    )
    assert mixed.status_code == 201
    assert [r["label"] for r in mixed.json()] == ["CONFLICT", "NOT_EVALUATED"]

    assert client.post(
        "/api/v1/co-applicability/evaluate-batch",
        json={"pairs": [{"eval_a_id": ev_a_id, "eval_b_id": ev_b_id}] * 50, "rules": [rule]},
    ).status_code == 201

    # 3. Batch > 50 rejected
    oversized = client.post(
        "/api/v1/co-applicability/evaluate-batch",
        json={"pairs": [{"eval_a_id": ev_a_id, "eval_b_id": ev_b_id}] * 51, "rules": [rule]},
    )
    assert oversized.status_code == 422

    # Cleanup
    with Session(engine) as session:
        for pid in (p1_id, p2_id):
            p = session.get(Patient, pid)
            if p:
                session.delete(p)
        session.flush()
        for vid in (vid_a, vid_b):
            obj = session.get(RecommendationObjectRecord, vid)
            if obj:
                session.delete(obj)
        session.commit()
