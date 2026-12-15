import csv
import io
import json
from datetime import datetime, timezone
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.domain.recommendations.schemas import RecommendationObject, ReviewStatus
from app.persistence.models.recommendation import (
    RecommendationAuditEvent,
    RecommendationObjectRecord,
)

ALLOWED_REVIEW_TRANSITIONS: dict[ReviewStatus, set[ReviewStatus]] = {
    ReviewStatus.DRAFT: {
        ReviewStatus.REVIEWED,
        ReviewStatus.NEEDS_CLARIFICATION,
        ReviewStatus.AMBIGUOUS,
        ReviewStatus.REJECTED,
    },
    ReviewStatus.NEEDS_CLARIFICATION: {
        ReviewStatus.DRAFT,
        ReviewStatus.REVIEWED,
        ReviewStatus.AMBIGUOUS,
        ReviewStatus.REJECTED,
    },
    ReviewStatus.REVIEWED: {
        ReviewStatus.APPROVED,
        ReviewStatus.NEEDS_CLARIFICATION,
        ReviewStatus.AMBIGUOUS,
        ReviewStatus.REJECTED,
    },
    ReviewStatus.AMBIGUOUS: {
        ReviewStatus.DRAFT,
        ReviewStatus.NEEDS_CLARIFICATION,
        ReviewStatus.REJECTED,
    },
    ReviewStatus.APPROVED: {
        ReviewStatus.REJECTED,
    },
    ReviewStatus.REJECTED: {
        ReviewStatus.DRAFT,
    },
}

_VERSION_IGNORE_FIELDS = {"ro_version_id", "review_status", "reviewer_id", "reviewed_at"}
_CSV_JSON_FIELDS = {
    "source_span",
    "predicate_logic",
    "units_thresholds",
    "temporal_constraints",
    "reviewer_provenance",
    "condition_scope",
    "population_criteria",
    "inclusion_criteria",
    "exclusion_criteria",
    "required_facts",
    "exceptions",
}


def _compute_changed_fields(previous_payload: dict[str, Any], new_payload: dict[str, Any]) -> list[str]:
    all_keys = sorted((set(previous_payload) | set(new_payload)) - _VERSION_IGNORE_FIELDS)
    return [k for k in all_keys if previous_payload.get(k) != new_payload.get(k)]


def import_candidate_ros(
    db: Session,
    items: list[dict[str, Any]],
    actor_id: str = "importer",
    actor_role: str = "system_importer",
) -> list[RecommendationObjectRecord]:
    """Import candidate ROs as DRAFT/AMBIGUOUS (never executable until human approval).

    If another version for the same ro_id already exists, links previous_version_id and
    records changed_fields in the audit trail while preserving the prior RO version.
    """
    records: list[RecommendationObjectRecord] = []
    for raw in items:
        ro = RecommendationObject.model_validate(raw)
        initial_status = (
            ReviewStatus.AMBIGUOUS if ro.is_ambiguous else ReviewStatus.DRAFT
        )
        # Force draft/non-executable state on import regardless of input
        payload = ro.model_dump(mode="json")
        payload["review_status"] = initial_status.value

        existing = db.get(RecommendationObjectRecord, ro.ro_version_id)
        if existing is not None:
            records.append(existing)
            continue

        prior = db.scalars(
            select(RecommendationObjectRecord)
            .where(RecommendationObjectRecord.ro_id == ro.ro_id)
            .order_by(RecommendationObjectRecord.created_at.desc())
            .limit(1)
        ).first()

        previous_version_id: str | None = None
        changed_fields: list[str] = []
        notes = "Candidate RO imported."
        if prior is not None:
            previous_version_id = prior.ro_version_id
            changed_fields = _compute_changed_fields(prior.payload, payload)
            notes = f"New version imported from {previous_version_id}."

        record = RecommendationObjectRecord(
            ro_version_id=ro.ro_version_id,
            ro_id=ro.ro_id,
            previous_version_id=previous_version_id,
            schema_version=ro.schema_version,
            guideline_id=ro.guideline_id.value,
            guideline_version_year=ro.guideline_version_year,
            review_status=initial_status.value,
            is_executable=False,
            is_ambiguous=ro.is_ambiguous,
            extraction_source=ro.extraction_source,
            payload=payload,
        )
        db.add(record)
        db.flush()
        db.add(
            RecommendationAuditEvent(
                ro_id=ro.ro_id,
                ro_version_id=ro.ro_version_id,
                from_status=None,
                to_status=initial_status.value,
                actor_id=actor_id,
                actor_role=actor_role,
                previous_version_id=previous_version_id,
                changed_fields=changed_fields,
                notes=notes,
            )
        )
        records.append(record)

    db.commit()
    return records


def import_candidate_ros_from_csv(
    db: Session,
    csv_content: str,
    actor_id: str = "csv_importer",
    actor_role: str = "system_importer",
) -> list[RecommendationObjectRecord]:
    """Parse candidate ROs from CSV text and import them via the controlled workflow."""
    reader = csv.DictReader(io.StringIO(csv_content))
    items: list[dict[str, Any]] = []
    for row in reader:
        item: dict[str, Any] = {}
        for key, raw_value in row.items():
            if key is None:
                continue
            value = raw_value.strip() if isinstance(raw_value, str) else raw_value
            if value == "":
                continue
            if key in _CSV_JSON_FIELDS:
                item[key] = json.loads(value)
            elif key == "guideline_version_year":
                item[key] = int(value)
            elif key == "is_ambiguous":
                item[key] = value.lower() in {"true", "1", "yes"}
            else:
                item[key] = value
        items.append(item)

    return import_candidate_ros(db, items, actor_id=actor_id, actor_role=actor_role)


def transition_ro_review_status(
    db: Session,
    ro_version_id: str,
    to_status: ReviewStatus,
    reviewer_id: str,
    reviewer_role: str = "reviewer",
    notes: str | None = None,
) -> RecommendationObjectRecord:
    """Transition an RO's review status using ALLOWED_REVIEW_TRANSITIONS and audit the event."""
    if not reviewer_id.strip():
        raise AppError(
            message="reviewer_id must not be blank.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            error_code="INVALID_REVIEWER",
        )
    if not reviewer_role.strip():
        raise AppError(
            message="reviewer_role must not be blank.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            error_code="INVALID_REVIEWER_ROLE",
        )

    record = db.get(RecommendationObjectRecord, ro_version_id)
    if record is None:
        raise AppError(
            message=f"RecommendationObject '{ro_version_id}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="RO_NOT_FOUND",
        )

    current_status = ReviewStatus(record.review_status)
    allowed_next = ALLOWED_REVIEW_TRANSITIONS.get(current_status, set())
    if to_status not in allowed_next:
        raise AppError(
            message=f"Transition from '{current_status.value}' to '{to_status.value}' is not allowed.",
            status_code=status.HTTP_409_CONFLICT,
            error_code="INVALID_STATUS_TRANSITION",
        )

    if to_status == ReviewStatus.APPROVED:
        if record.is_ambiguous:
            raise AppError(
                message="Ambiguous ROs cannot be approved into the executable corpus.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                error_code="AMBIGUOUS_RO_CANNOT_BE_APPROVED",
            )
        if record.payload.get("predicate_logic") is None:
            raise AppError(
                message="ROs without executable predicate_logic cannot be approved.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                error_code="MISSING_PREDICATE_LOGIC",
            )

    from_status = record.review_status
    now = datetime.now(timezone.utc)
    record.review_status = to_status.value
    record.is_executable = to_status == ReviewStatus.APPROVED
    record.reviewer_id = reviewer_id.strip()
    record.reviewed_at = now

    updated_payload = dict(record.payload)
    updated_payload["review_status"] = to_status.value
    updated_payload["reviewer_id"] = record.reviewer_id
    updated_payload["reviewed_at"] = now.isoformat()
    record.payload = updated_payload

    db.add(
        RecommendationAuditEvent(
            ro_id=record.ro_id,
            ro_version_id=record.ro_version_id,
            from_status=from_status,
            to_status=to_status.value,
            actor_id=record.reviewer_id,
            actor_role=reviewer_role.strip(),
            previous_version_id=record.previous_version_id,
            changed_fields=["review_status"],
            notes=notes,
        )
    )
    db.commit()
    db.refresh(record)
    return record


def list_executable_ros(
    db: Session,
    guideline_id: str | None = None,
) -> list[RecommendationObjectRecord]:
    """Return only APPROVED, executable ROs."""
    stmt = select(RecommendationObjectRecord).where(
        RecommendationObjectRecord.review_status == ReviewStatus.APPROVED.value,
        RecommendationObjectRecord.is_executable.is_(True),
    )
    if guideline_id is not None:
        stmt = stmt.where(RecommendationObjectRecord.guideline_id == guideline_id)
    return list(db.scalars(stmt).all())
