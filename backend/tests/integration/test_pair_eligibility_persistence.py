import os
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy.orm import Session

from app.domain.co_applicability.eligibility import (
    PairEligibilityInput,
    check_pair_eligibility,
    persist_pair_eligibility,
)
from app.domain.guidelines.seed import seed_guideline_sources
from app.domain.recommendations.schemas import ReviewStatus
from app.domain.recommendations.workflow import (
    import_candidate_ros,
    transition_ro_review_status,
)
from app.persistence.database import get_engine
from app.persistence.models.applicability import ApplicabilityEvaluationRecord
from app.persistence.models.co_applicability import CoApplicabilityRecord
from app.persistence.models.patient import Assessment, Patient
from app.persistence.models.recommendation import RecommendationObjectRecord


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL persistence tests.",
)
def test_persist_pair_eligibility_round_trip() -> None:
    engine = get_engine()
    t0 = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    ro_a_id = f"RO-ELIG-A-{uuid.uuid4().hex[:6]}"
    ro_b_id = f"RO-ELIG-B-{uuid.uuid4().hex[:6]}"

    with Session(engine) as session:
        seed_guideline_sources(session)
        imported = import_candidate_ros(
            session,
            [
                {
                    "ro_id": ro_a_id,
                    "guideline_id": "G01",
                    "guideline_version_year": 2024,
                    "source_span": {"section": "Ch 3", "pdf_page": 45, "source_span_text": "Span A"},
                    "original_text": "Text A",
                    "normalized_statement": "Norm A",
                    "required_facts": ["egfr"],
                    "predicate_logic": {"fact": "egfr", "op": ">=", "value": 20.0},
                },
                {
                    "ro_id": ro_b_id,
                    "guideline_id": "G03",
                    "guideline_version_year": 2025,
                    "source_span": {"section": "Ch 2", "pdf_page": 10, "source_span_text": "Span B"},
                    "original_text": "Text B",
                    "normalized_statement": "Norm B",
                    "required_facts": ["sbp"],
                    "predicate_logic": {"fact": "sbp", "op": ">=", "value": 130.0},
                },
            ],
        )
        vid_a, vid_b = imported[0].ro_version_id, imported[1].ro_version_id
        for vid in (vid_a, vid_b):
            transition_ro_review_status(session, vid, ReviewStatus.REVIEWED, "r1", "clinician")
            transition_ro_review_status(session, vid, ReviewStatus.APPROVED, "r2", "lead")

        patient = Patient(pseudonym_id=f"SYN-ELIG-{uuid.uuid4().hex[:6]}")
        session.add(patient)
        session.flush()
        assessment = Assessment(patient_id=patient.id, assessed_as_of=t0)
        session.add(assessment)
        session.flush()

        eval_a = ApplicabilityEvaluationRecord(
            patient_id=patient.id,
            assessment_id=assessment.id,
            ro_id=ro_a_id,
            ro_version_id=vid_a,
            guideline_id="G01",
            assessed_as_of=t0,
            max_age_days=180,
            interpreter_version="1.0.0",
            label="NOT_APPLICABLE",
            snapshot_payload={},
        )
        eval_b = ApplicabilityEvaluationRecord(
            patient_id=patient.id,
            assessment_id=assessment.id,
            ro_id=ro_b_id,
            ro_version_id=vid_b,
            guideline_id="G03",
            assessed_as_of=t0,
            max_age_days=180,
            interpreter_version="1.0.0",
            label="APPLICABLE",
            snapshot_payload={},
        )
        session.add_all([eval_a, eval_b])
        session.flush()

        elig = check_pair_eligibility(
            PairEligibilityInput(
                ro_version_id=vid_a,
                review_status="APPROVED",
                is_executable=True,
                patient_id=patient.id,
                assessment_id=assessment.id,
                assessed_as_of=t0,
                label="NOT_APPLICABLE",
            ),
            PairEligibilityInput(
                ro_version_id=vid_b,
                review_status="APPROVED",
                is_executable=True,
                patient_id=patient.id,
                assessment_id=assessment.id,
                assessed_as_of=t0,
                label="APPLICABLE",
            ),
        )
        saved = persist_pair_eligibility(session, eval_a.id, eval_b.id, elig)
        loaded = session.get(CoApplicabilityRecord, saved.id)
        assert loaded is not None
        assert loaded.eligible is False
        assert loaded.label == "NOT_EVALUATED"
        assert loaded.eval_a_id == eval_a.id
        assert loaded.eval_b_id == eval_b.id
        assert loaded.ro_a_version_id == vid_a
        assert loaded.ro_b_version_id == vid_b

        # Cleanup
        session.delete(patient)
        session.flush()
        for vid in (vid_a, vid_b):
            obj = session.get(RecommendationObjectRecord, vid)
            if obj:
                session.delete(obj)
        session.commit()
