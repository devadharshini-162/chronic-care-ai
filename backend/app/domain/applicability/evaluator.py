from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from app.domain.applicability.predicates import (
    PREDICATE_INTERPRETER_VERSION,
    PredicateOutcome,
    evaluate_predicate,
)
from app.domain.facts.snapshot import PatientSnapshot
from app.domain.recommendations.schemas import (
    RecommendationObject,
    ReviewStatus,
    _to_jsonable,
)


class ApplicabilityLabel(str, Enum):
    APPLICABLE = "APPLICABLE"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNKNOWN = "UNKNOWN"


_PROTOCOL_REASON_MAP: dict[str, str] = {
    "AMBIGUOUS_UNIT": "AMBIGUOUS_UNIT",
    "CONFLICTING_VALUES": "CONFLICTING_VALUES",
    "STALE_VALUE": "STALE_VALUE",
    "OUTSIDE_VALIDITY_WINDOW": "STALE_VALUE",
    "MISSING_OBSERVED_AT": "INSUFFICIENT_CONTEXT",
    "MISSING_VALUE": "MISSING_VALUE",
    "INSUFFICIENT_CONTEXT": "INSUFFICIENT_CONTEXT",
}

UNKNOWN_REASON_PRECEDENCE: tuple[str, ...] = (
    "AMBIGUOUS_UNIT",
    "CONFLICTING_VALUES",
    "STALE_VALUE",
    "MISSING_VALUE",
    "INSUFFICIENT_CONTEXT",
)


def _select_primary_unknown_reason(unknown_reasons: dict[str, str]) -> str | None:
    if not unknown_reasons:
        return None
    mapped = {_PROTOCOL_REASON_MAP.get(r, "INSUFFICIENT_CONTEXT") for r in unknown_reasons.values()}
    for reason in UNKNOWN_REASON_PRECEDENCE:
        if reason in mapped:
            return reason
    return "INSUFFICIENT_CONTEXT"


class ApplicabilityResult(BaseModel):
    ro_id: str
    ro_version_id: str
    guideline_id: str
    assessed_as_of: datetime
    label: ApplicabilityLabel
    primary_unknown_reason: str | None = None
    unknown_reasons: dict[str, str] = Field(default_factory=dict)
    missing_facts: list[str] = Field(default_factory=list)
    facts_used: list[str] = Field(default_factory=list)
    interpreter_version: str = PREDICATE_INTERPRETER_VERSION
    trace: list[str] = Field(default_factory=list)


def evaluate_applicability(
    ro: RecommendationObject,
    snapshot: PatientSnapshot,
) -> ApplicabilityResult:
    """Deterministically evaluate whether an approved RO applies to a PatientSnapshot."""
    trace: list[str] = [
        f"Evaluating {ro.ro_id} ({ro.ro_version_id}) at {snapshot.assessed_as_of.isoformat()}."
    ]

    if ro.review_status != ReviewStatus.APPROVED or ro.is_ambiguous or ro.predicate_logic is None:
        trace.append(
            f"RO is not executable (review_status={ro.review_status.value}, is_ambiguous={ro.is_ambiguous})."
        )
        return ApplicabilityResult(
            ro_id=ro.ro_id,
            ro_version_id=ro.ro_version_id or "",
            guideline_id=ro.guideline_id.value,
            assessed_as_of=snapshot.assessed_as_of,
            label=ApplicabilityLabel.UNKNOWN,
            primary_unknown_reason="INSUFFICIENT_CONTEXT",
            unknown_reasons={"_ro": "INSUFFICIENT_CONTEXT"},
            trace=trace,
        )

    eval_res = evaluate_predicate(
        _to_jsonable(ro.predicate_logic),
        snapshot,
        required_facts=ro.required_facts,
        missing_data_policy=dict(ro.missing_data_policy),
    )

    mapped_unknown_reasons = {
        k: _PROTOCOL_REASON_MAP.get(v, "INSUFFICIENT_CONTEXT")
        for k, v in eval_res.unknown_reasons.items()
    }

    if eval_res.outcome == PredicateOutcome.TRUE:
        label = ApplicabilityLabel.APPLICABLE
        primary_reason = None
        trace.append(f"Predicate satisfied using facts: {eval_res.facts_used}.")
    elif eval_res.outcome == PredicateOutcome.FALSE:
        label = ApplicabilityLabel.NOT_APPLICABLE
        primary_reason = None
        trace.append(f"Predicate not satisfied using facts: {eval_res.facts_used}.")
    else:
        label = ApplicabilityLabel.UNKNOWN
        primary_reason = _select_primary_unknown_reason(mapped_unknown_reasons)
        trace.append(
            f"Predicate outcome UNKNOWN (primary_reason={primary_reason}, details={mapped_unknown_reasons})."
        )

    return ApplicabilityResult(
        ro_id=ro.ro_id,
        ro_version_id=ro.ro_version_id or "",
        guideline_id=ro.guideline_id.value,
        assessed_as_of=snapshot.assessed_as_of,
        label=label,
        primary_unknown_reason=primary_reason,
        unknown_reasons=mapped_unknown_reasons,
        missing_facts=eval_res.missing_facts,
        facts_used=eval_res.facts_used,
        interpreter_version=eval_res.interpreter_version,
        trace=trace,
    )
