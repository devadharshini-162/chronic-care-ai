# ADR-0001: Patient Facts, Canonical Units, and As-Of Snapshots

- **Date**: 2026-12-15
- **Status**: Accepted
- **Related Issue / Sprint Task**: Sprint 02 (S02-T01, S02-T02, S02-T03, S02-T04)

## Context

ChronicCare requires a deterministic, auditable representation of patient observations before any guideline applicability or co-applicability logic is implemented. Observations may arrive in heterogeneous clinical units, from multiple sources, or at timestamps after a target assessment date.

## Decision

1. **Pseudonymous Patient Separation**:
   - `patients` stores only a UUID primary key, a unique synthetic `pseudonym_id`, and `created_at`. No PII is persisted.
2. **Canonical Units & Original-Value Preservation**:
   - `app/domain/facts/units.py` defines canonical units for the frozen T2DM/HTN/CKD scope (`egfr`: `mL/min/1.73m2`, `uacr`: `mg/g`, `hba1c`: `%`, `fasting_glucose`/`glucose`: `mg/dL`, `sbp`/`dbp`: `mmHg`, `potassium`: `mmol/L`, `creatinine`: `mg/dL`, `bmi`: `kg/m2`, `age`: `years`).
   - Approved conversions (e.g., IFCC `mmol/mol` → NGSP `%`, `mmol/L` → `mg/dL`, `umol/L` → `mg/dL`, `kPa` → `mmHg`, `mg/mmol` → `mg/g`) are applied deterministically while preserving `original_value` and `original_unit` alongside `canonical_value` and `canonical_unit`.
   - Incompatible or ambiguous units raise `UnitValidationError` (`422 AMBIGUOUS_OR_UNSUPPORTED_UNIT`).
3. **Temporal Validity & 180-Day Default Freshness**:
   - All `observed_at`, `recorded_at`, and `assessed_as_of` timestamps must be timezone-aware.
   - `build_as_of_snapshot` excludes future observations (`observed_at > assessed_as_of`) and `INVALID` records.
   - Default freshness window is `max_age_days = 180` (configurable per snapshot request). Observations older than `max_age_days` or marked `STALE` emit `FactStatus.STALE_VALUE`.
   - Multiple observations at the latest `observed_at` with differing canonical values emit `FactStatus.CONFLICTING_VALUES`.

## Alternatives Considered

- **Storing only converted values**: Rejected because losing original units/values breaks auditability and source verification.
- **Hardcoding a single fixed freshness window**: Rejected in favor of a `180`-day default that can be overridden per assessment query.

## Consequences

- Downstream applicability engines receive deterministic, unit-normalized, as-of snapshots with explicit `VALID`, `STALE_VALUE`, `CONFLICTING_VALUES`, and `AMBIGUOUS_UNIT` states.

## Protocol Impact

- [x] None — aligns with Frozen Research Protocol v1.0
