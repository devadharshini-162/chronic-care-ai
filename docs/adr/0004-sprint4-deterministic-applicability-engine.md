# ADR-0004: Deterministic Applicability Engine & Metamorphic Verification

- **Date**: 2026-12-16
- **Status**: Accepted
- **Related Issue / Sprint Task**: Sprint 04 (S04-T01, S04-T02, S04-T03, S04-T04)

## Context

ChronicCare requires a deterministic, auditable, three-state applicability engine (`APPLICABLE`, `NOT_APPLICABLE`, `UNKNOWN`) that cannot be overridden by an LLM and never collapses missing, stale, conflicting, or ambiguous data into `FALSE`.

## Decision

1. **Safe Versioned Predicate Interpreter (`S04-T01`)**:
   - `PREDICATE_INTERPRETER_VERSION = "1.0.0"` in `app/domain/applicability/predicates.py`.
   - Supports `==`, `!=`, `<`, `<=`, `>`, `>=`, `in`, `not_in`, `exists`, `age_days_le`, `age_days_ge`, and `all`/`any`/`not` Kleene logic without `eval`/`exec`.
   - Enforces `required_facts` declaration, `missing_data_policy`, and `[valid_from, valid_to]` validity windows.
2. **Three-State Evaluator & Protocol Reason Precedence (`S04-T02`)**:
   - `evaluate_applicability` maps all internal unknown reasons to the 5 protocol reason codes in deterministic priority order: `AMBIGUOUS_UNIT > CONFLICTING_VALUES > STALE_VALUE > MISSING_VALUE > INSUFFICIENT_CONTEXT`.
3. **Persistence & Replay (`S04-T03`)**:
   - `applicability_evaluations` stores `ro_version_id`, `max_age_days`, `interpreter_version`, `snapshot_payload`, `label`, `unknown_reasons`, `facts_used`, and `trace` for reproducible replay.
   - Blocks `DRAFT`, `REJECTED`, `AMBIGUOUS`, and `is_executable=False` ROs (`422 RO_NOT_EXECUTABLE`) and bounds batches to `1..50` unique `ro_version_ids`.
4. **Metamorphic & Property-Based Testing (`S04-T04`)**:
   - Hypothesis tests verify invariance under irrelevant facts, future-dated facts, missing/stale degradation, and equivalent unit conversions.

## Protocol Impact

- [x] None — aligns with Frozen Research Protocol v1.0 and ADR-0003.
