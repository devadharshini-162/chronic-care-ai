from collections import Counter
from datetime import datetime, timezone

from pydantic import BaseModel

from app.domain.guidelines.schemas import FrozenGuidelineId
from app.domain.recommendations.schemas import ReviewStatus

MINIMUM_RO_COUNT = 120
TARGET_RO_MIN = 200
TARGET_RO_MAX = 250
REDUCED_SCOPE_FLOOR = 60

_REVIEWED_STATUSES = {ReviewStatus.REVIEWED.value, ReviewStatus.APPROVED.value}


class CorpusCoverageAudit(BaseModel):
    """Deterministic coverage and quality audit of the active Recommendation Object corpus."""

    generated_at: datetime
    total_records: int
    active_ro_count: int
    reviewed_count: int
    approved_executable_count: int
    ambiguous_count: int
    by_guideline: dict[str, int]
    by_status: dict[str, int]
    minimum_required: int = MINIMUM_RO_COUNT
    target_min: int = TARGET_RO_MIN
    target_max: int = TARGET_RO_MAX
    reduced_scope_floor: int = REDUCED_SCOPE_FLOOR
    meets_minimum_120: bool
    meets_target_200: bool
    clinical_reviewer_confirmed: bool = False
    g02_cleared_for_mining: bool = False
    blocked_gates: list[str]


def _deduplicate_latest_versions(records: list[dict]) -> list[dict]:
    """Keep only the latest active version per ro_id, excluding superseded versions."""
    superseded_ids = {
        rec["previous_version_id"]
        for rec in records
        if rec.get("previous_version_id")
    }
    latest_by_ro_id: dict[str, dict] = {}
    for idx, rec in enumerate(records):
        vid = rec.get("ro_version_id")
        if vid and vid in superseded_ids:
            continue
        ro_id = rec.get("ro_id") or f"__anon_{idx}"
        existing = latest_by_ro_id.get(ro_id)
        if existing is None:
            latest_by_ro_id[ro_id] = rec
        else:
            # Prefer newer created_at if available, otherwise later item
            if rec.get("created_at", "") >= existing.get("created_at", ""):
                latest_by_ro_id[ro_id] = rec
    return list(latest_by_ro_id.values())


def compute_corpus_coverage_audit(
    records: list[dict],
    *,
    clinical_reviewer_confirmed: bool = False,
    g02_cleared_for_mining: bool = False,
) -> CorpusCoverageAudit:
    """Compute active-corpus coverage counts and blocked gates without fabricating counts."""
    active_records = _deduplicate_latest_versions(records)

    by_guideline: Counter[str] = Counter({g.value: 0 for g in FrozenGuidelineId})
    by_status: Counter[str] = Counter({s.value: 0 for s in ReviewStatus})
    reviewed_count = 0
    approved_executable = 0
    ambiguous = 0

    for rec in active_records:
        gid = rec.get("guideline_id", "UNKNOWN")
        status = rec.get("review_status", "DRAFT")
        by_guideline[gid] += 1
        by_status[status] += 1
        if status in _REVIEWED_STATUSES:
            reviewed_count += 1
        if status == ReviewStatus.APPROVED.value and rec.get("is_executable") is True:
            approved_executable += 1
        if rec.get("is_ambiguous") is True or status == ReviewStatus.AMBIGUOUS.value:
            ambiguous += 1

    blocked_gates: list[str] = []
    if not g02_cleared_for_mining:
        blocked_gates.append(
            "G02_LICENSING: G02 (ADA Standards of Care 2026) is NOT CLEARED FOR TEXT MINING/ML pending written ADA permission."
        )
    if not clinical_reviewer_confirmed:
        blocked_gates.append(
            "CLINICAL_REVIEWER_AVAILABILITY: Qualified independent clinical reviewers are not yet confirmed; clinical validation claims are blocked."
        )
    if reviewed_count < MINIMUM_RO_COUNT:
        blocked_gates.append(
            f"RO_CORPUS_THRESHOLD: {reviewed_count} reviewed ROs < {MINIMUM_RO_COUNT} minimum required."
        )

    return CorpusCoverageAudit(
        generated_at=datetime.now(timezone.utc),
        total_records=len(records),
        active_ro_count=len(active_records),
        reviewed_count=reviewed_count,
        approved_executable_count=approved_executable,
        ambiguous_count=ambiguous,
        by_guideline=dict(by_guideline),
        by_status=dict(by_status),
        meets_minimum_120=reviewed_count >= MINIMUM_RO_COUNT,
        meets_target_200=reviewed_count >= TARGET_RO_MIN,
        clinical_reviewer_confirmed=clinical_reviewer_confirmed,
        g02_cleared_for_mining=g02_cleared_for_mining,
        blocked_gates=blocked_gates,
    )
