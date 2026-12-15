# Sprint 04 Exit Review & Gate G5 Assessment

- **Date**: 2026-12-16
- **Baseline**: Frozen Research Protocol v1.0 + [ADR-0003](../adr/0003-protocol-amendment-engineering-evaluation-scope.md) + [ADR-0004](../adr/0004-sprint4-deterministic-applicability-engine.md)

## 1. Supported Predicate Pass-Rate Report
- **Predicate & Evaluator Unit/Property Suite**: **100% pass rate** across all deterministic, boundary, temporal, malformed-input, and Hypothesis metamorphic tests.
- **API & Persistence Integration Suite**: **100% pass rate** across single evaluation, replay independence, blocked non-executable ROs, and bounded batch (`1..50`) checks.

## 2. Gate G5 Applicability Assessment
- **Deterministic three-state engine (`APPLICABLE`, `NOT_APPLICABLE`, `UNKNOWN`)**: **PASS**
- **5-code `UNKNOWN` reason mapping & precedence**: **PASS**
- **No `eval`/`exec`; interpreter versioned (`1.0.0`)**: **PASS**
- **Persisted replay & blocked unapproved ROs**: **PASS**
- **Metamorphic invariants (irrelevant facts, future facts, missing/stale, equivalent units)**: **PASS**

## 3. Unfinished Work Carried Forward
- `RO_CORPUS_THRESHOLD` (`0 / 60` reviewed ROs per ADR-0003) and `G02_LICENSING` (written ADA permission) remain open from Sprint 3 and are carried forward.
