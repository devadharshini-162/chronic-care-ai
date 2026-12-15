import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from enum import Enum

from pydantic import BaseModel

from app.domain.facts.units import UnitValidationError, normalize_observation
from app.persistence.models.patient import PatientObservation


class FactStatus(str, Enum):
    VALID = "VALID"
    STALE_VALUE = "STALE_VALUE"
    CONFLICTING_VALUES = "CONFLICTING_VALUES"
    AMBIGUOUS_UNIT = "AMBIGUOUS_UNIT"
    MISSING_VALUE = "MISSING_VALUE"


class SnapshotFact(BaseModel):
    code: str
    status: FactStatus
    canonical_value: float | None = None
    canonical_unit: str | None = None
    original_value: float | None = None
    original_unit: str | None = None
    observed_at: datetime | None = None
    recorded_at: datetime | None = None
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    source: str | None = None
    provenance: str | None = None
    reason: str | None = None


class PatientSnapshot(BaseModel):
    patient_id: uuid.UUID
    assessment_id: uuid.UUID | None = None
    assessed_as_of: datetime
    facts: dict[str, SnapshotFact]
    excluded_future_count: int = 0


def build_as_of_snapshot(
    patient_id: uuid.UUID,
    assessed_as_of: datetime,
    observations: list[PatientObservation],
    max_age_days: int = 180,
    assessment_id: uuid.UUID | None = None,
) -> PatientSnapshot:
    """Build a deterministic as-of patient fact snapshot, excluding future facts."""
    excluded_future_count = 0
    by_code: dict[str, list[PatientObservation]] = defaultdict(list)

    for obs in observations:
        if obs.observed_at > assessed_as_of:
            excluded_future_count += 1
            continue
        if obs.validity_status == "INVALID":
            continue
        by_code[obs.code.strip().lower()].append(obs)

    facts: dict[str, SnapshotFact] = {}
    max_age = timedelta(days=max_age_days)

    for code, obs_list in by_code.items():
        latest_ts = max(o.observed_at for o in obs_list)
        latest_obs = [o for o in obs_list if o.observed_at == latest_ts]

        # Normalize all observations at the latest timestamp
        normalized_pairs = []
        unit_error: str | None = None
        for o in latest_obs:
            try:
                norm = normalize_observation(o.code, o.value, o.unit)
                normalized_pairs.append((o, norm))
            except UnitValidationError as exc:
                unit_error = exc.message
                break

        if unit_error is not None:
            first = latest_obs[0]
            facts[code] = SnapshotFact(
                code=code,
                status=FactStatus.AMBIGUOUS_UNIT,
                original_value=first.value,
                original_unit=first.unit,
                observed_at=first.observed_at,
                recorded_at=first.recorded_at,
                source=first.source,
                provenance=first.provenance,
                reason=unit_error,
            )
            continue

        # Check for conflicting values at the same latest timestamp
        distinct_values = {round(norm.canonical_value, 6) for _, norm in normalized_pairs}
        if len(distinct_values) > 1 or any(
            o.validity_status == "CONFLICTING" for o, _ in normalized_pairs
        ):
            first_obs, first_norm = normalized_pairs[0]
            facts[code] = SnapshotFact(
                code=code,
                status=FactStatus.CONFLICTING_VALUES,
                canonical_value=None,
                canonical_unit=first_norm.canonical_unit,
                original_value=first_obs.value,
                original_unit=first_obs.unit,
                observed_at=first_obs.observed_at,
                recorded_at=first_obs.recorded_at,
                source=first_obs.source,
                provenance=first_obs.provenance,
                reason="Multiple conflicting values recorded at the latest observation timestamp.",
            )
            continue

        chosen_obs, chosen_norm = normalized_pairs[0]
        if (assessed_as_of - chosen_obs.observed_at) > max_age or chosen_obs.validity_status == "STALE":
            facts[code] = SnapshotFact(
                code=code,
                status=FactStatus.STALE_VALUE,
                canonical_value=chosen_norm.canonical_value,
                canonical_unit=chosen_norm.canonical_unit,
                original_value=chosen_norm.original_value,
                original_unit=chosen_norm.original_unit,
                observed_at=chosen_obs.observed_at,
                recorded_at=chosen_obs.recorded_at,
                source=chosen_obs.source,
                provenance=chosen_obs.provenance,
                reason=f"Observation is older than {max_age_days} days or marked STALE.",
            )
            continue

        facts[code] = SnapshotFact(
            code=code,
            status=FactStatus.VALID,
            canonical_value=chosen_norm.canonical_value,
            canonical_unit=chosen_norm.canonical_unit,
            original_value=chosen_norm.original_value,
            original_unit=chosen_norm.original_unit,
            observed_at=chosen_obs.observed_at,
            recorded_at=chosen_obs.recorded_at,
            valid_from=getattr(chosen_obs, "valid_from", None) or chosen_obs.observed_at,
            valid_to=getattr(chosen_obs, "valid_to", None) or (chosen_obs.observed_at + max_age),
            source=chosen_obs.source,
            provenance=chosen_obs.provenance,
        )

    return PatientSnapshot(
        patient_id=patient_id,
        assessment_id=assessment_id,
        assessed_as_of=assessed_as_of,
        facts=facts,
        excluded_future_count=excluded_future_count,
    )
