import csv
import io
import json
import os
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.domain.guidelines.seed import seed_guideline_sources
from app.domain.recommendations.schemas import ReviewStatus
from app.domain.recommendations.workflow import (
    import_candidate_ros,
    import_candidate_ros_from_csv,
    list_executable_ros,
    transition_ro_review_status,
)
from app.persistence.database import get_engine
from app.persistence.models.recommendation import (
    RecommendationAuditEvent,
    RecommendationObjectRecord,
)


def _candidate_ro(
    ro_id: str,
    *,
    is_ambiguous: bool = False,
    normalized_statement: str = "Initiate SGLT2i if eGFR >= 20 mL/min/1.73m2.",
) -> dict:
    return {
        "ro_id": ro_id,
        "guideline_id": "G01",
        "guideline_version_year": 2024,
        "source_span": {
            "section": "Chapter 3",
            "pdf_page": 45,
            "printed_page": "S160",
            "source_span_text": "Initiate SGLT2i when eGFR >= 20 mL/min/1.73m2.",
        },
        "original_text": "Initiate SGLT2i when eGFR >= 20 mL/min/1.73m2.",
        "normalized_statement": normalized_statement,
        "required_facts": ["egfr"],
        "predicate_logic": None if is_ambiguous else {"all": [{"fact": "egfr", "op": ">=", "value": 20}]},
        "is_ambiguous": is_ambiguous,
        "ambiguity_notes": "Qualitative threshold." if is_ambiguous else None,
        "review_status": "APPROVED",  # Must be forced to DRAFT/AMBIGUOUS on import
        "extraction_source": "llm_draft_v1",
    }


def _ro_to_csv(ro: dict) -> str:
    fieldnames = list(ro.keys())
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    row = {}
    for k, v in ro.items():
        if v is None:
            row[k] = ""
        elif isinstance(v, (dict, list)):
            row[k] = json.dumps(v)
        else:
            row[k] = str(v)
    writer.writerow(row)
    return buf.getvalue()


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL workflow tests.",
)
def test_ro_import_review_approval_and_audit_history() -> None:
    engine = get_engine()
    ro_id = f"RO-WF-{uuid.uuid4().hex[:6]}"
    amb_id = f"RO-AMB-{uuid.uuid4().hex[:6]}"

    with Session(engine) as session:
        seed_guideline_sources(session)
        imported = import_candidate_ros(
            session,
            [_candidate_ro(ro_id), _candidate_ro(amb_id, is_ambiguous=True)],
            actor_id="batch_importer",
            actor_role="system_importer",
        )
        assert len(imported) == 2
        draft_rec, amb_rec = imported[0], imported[1]

        # Must be forced to DRAFT / AMBIGUOUS and non-executable
        assert draft_rec.review_status == "DRAFT"
        assert draft_rec.is_executable is False
        assert amb_rec.review_status == "AMBIGUOUS"
        assert amb_rec.is_executable is False

        # Direct DRAFT -> APPROVED must be rejected by transition matrix
        with pytest.raises(AppError) as exc_info:
            transition_ro_review_status(
                session,
                draft_rec.ro_version_id,
                ReviewStatus.APPROVED,
                reviewer_id="clinician_1",
                reviewer_role="clinician",
            )
        assert exc_info.value.error_code == "INVALID_STATUS_TRANSITION"

        # Ambiguous RO cannot be approved (blocked by transition matrix)
        with pytest.raises(AppError):
            transition_ro_review_status(
                session,
                amb_rec.ro_version_id,
                ReviewStatus.APPROVED,
                reviewer_id="clinician_1",
                reviewer_role="clinician",
            )

        # DRAFT -> NEEDS_CLARIFICATION -> REVIEWED -> APPROVED
        clarify = transition_ro_review_status(
            session,
            draft_rec.ro_version_id,
            ReviewStatus.NEEDS_CLARIFICATION,
            reviewer_id="clinician_1",
            reviewer_role="clinical_reviewer",
            notes="Clarify patient population",
        )
        assert clarify.review_status == "NEEDS_CLARIFICATION"
        assert clarify.is_executable is False

        transition_ro_review_status(
            session,
            draft_rec.ro_version_id,
            ReviewStatus.REVIEWED,
            reviewer_id="clinician_1",
            reviewer_role="clinical_reviewer",
            notes="Checked span",
        )
        approved = transition_ro_review_status(
            session,
            draft_rec.ro_version_id,
            ReviewStatus.APPROVED,
            reviewer_id="clinician_2",
            reviewer_role="lead_clinician",
            notes="Approved for corpus",
        )
        assert approved.review_status == "APPROVED"
        assert approved.is_executable is True

        # APPROVED -> DRAFT is disallowed
        with pytest.raises(AppError) as exc_info:
            transition_ro_review_status(
                session,
                draft_rec.ro_version_id,
                ReviewStatus.DRAFT,
                reviewer_id="clinician_2",
                reviewer_role="lead_clinician",
            )
        assert exc_info.value.error_code == "INVALID_STATUS_TRANSITION"

        exec_ids_after = {r.ro_version_id for r in list_executable_ros(session)}
        assert draft_rec.ro_version_id in exec_ids_after

        # Audit history preserves statuses and roles
        events = list(
            session.scalars(
                select(RecommendationAuditEvent)
                .where(RecommendationAuditEvent.ro_version_id == draft_rec.ro_version_id)
                .order_by(RecommendationAuditEvent.created_at.asc())
            ).all()
        )
        assert [e.to_status for e in events] == [
            "DRAFT",
            "NEEDS_CLARIFICATION",
            "REVIEWED",
            "APPROVED",
        ]
        assert [e.actor_role for e in events] == [
            "system_importer",
            "clinical_reviewer",
            "clinical_reviewer",
            "lead_clinician",
        ]

        # Cleanup
        for rec in (draft_rec, amb_rec):
            obj = session.get(RecommendationObjectRecord, rec.ro_version_id)
            if obj:
                session.delete(obj)
        session.commit()


@pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to run live PostgreSQL workflow tests.",
)
def test_csv_import_and_version_change_history() -> None:
    engine = get_engine()
    ro_id = f"RO-CSV-{uuid.uuid4().hex[:6]}"

    with Session(engine) as session:
        seed_guideline_sources(session)
        csv_v1 = _ro_to_csv(_candidate_ro(ro_id))
        imported_v1 = import_candidate_ros_from_csv(session, csv_v1, actor_id="curator_1", actor_role="curator")
        assert len(imported_v1) == 1
        rec_v1 = imported_v1[0]
        assert rec_v1.review_status == "DRAFT"
        assert rec_v1.is_executable is False
        assert rec_v1.previous_version_id is None

        # Import edited v2 with changed normalized_statement
        csv_v2 = _ro_to_csv(
            _candidate_ro(
                ro_id,
                normalized_statement="Initiate SGLT2i for adults with T2DM/CKD if eGFR >= 20 mL/min/1.73m2.",
            )
        )
        imported_v2 = import_candidate_ros_from_csv(session, csv_v2, actor_id="curator_1", actor_role="curator")
        rec_v2 = imported_v2[0]
        assert rec_v2.ro_version_id != rec_v1.ro_version_id
        assert rec_v2.previous_version_id == rec_v1.ro_version_id

        # Previous version row is still preserved in DB
        assert session.get(RecommendationObjectRecord, rec_v1.ro_version_id) is not None

        # Audit event for v2 records previous_version_id and changed_fields
        v2_event = session.scalars(
            select(RecommendationAuditEvent)
            .where(RecommendationAuditEvent.ro_version_id == rec_v2.ro_version_id)
        ).first()
        assert v2_event is not None
        assert v2_event.previous_version_id == rec_v1.ro_version_id
        assert v2_event.actor_role == "curator"
        assert "normalized_statement" in v2_event.changed_fields

        # Cleanup (delete v2 first due to self-FK)
        session.delete(rec_v2)
        session.flush()
        session.delete(rec_v1)
        session.commit()
