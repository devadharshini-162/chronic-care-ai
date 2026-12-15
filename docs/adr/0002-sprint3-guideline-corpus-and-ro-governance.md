# ADR-0002: Guideline Corpus Archival, RO Schema, and Review Governance

- **Date**: 2026-12-15
- **Status**: Accepted
- **Related Issue / Sprint Task**: Sprint 03 (S03-T01, S03-T02, S03-T03, S03-T04)

## Context

Sprint 3 establishes the frozen 5-document guideline corpus (`G01`–`G05`), the Recommendation Object (RO) schema, the controlled import/review workflow, and the corpus coverage audit.

## Decision

1. **Frozen Source Archive & Licensing (`S03-T01`)**:
   - `guideline_sources` enforces `G01`–`G05` via PostgreSQL `CHECK` constraints and `data/guidelines/manifest.json` records SHA-256 checksums, `pdfinfo` page counts, `G03` parallel publication + 2 correction notices, and licensing restrictions.
   - `G02` (ADA Standards of Care 2026) is flagged `NOT_CLEARED_FOR_TEXT_MINING_ML`; its text is not extracted or processed.
2. **Immutable, Deeply Frozen RO Schema (`S03-T02`)**:
   - `RecommendationObject` (`schema_version = "1.0.0"`) is deeply frozen (`ConfigDict(frozen=True)`, `tuple` sequences, `MappingProxyType` dicts) with deterministic SHA-256 `ro_version_id`.
3. **Controlled Import & Review Gate (`S03-T03`)**:
   - JSON and CSV imports force `DRAFT` (or `AMBIGUOUS`) and `is_executable=False`.
   - `ALLOWED_REVIEW_TRANSITIONS` enforces `DRAFT → REVIEWED → APPROVED` (supporting `NEEDS_CLARIFICATION`, `AMBIGUOUS`, `REJECTED`) and records `actor_id`, `actor_role`, `previous_version_id`, and `changed_fields` in `recommendation_audit_events` while preserving prior RO versions.
4. **Corpus Coverage Audit (`S03-T04`)**:
   - `_deduplicate_latest_versions` keeps only the latest active version per `ro_id`, separates `reviewed_count` (`REVIEWED` + `APPROVED`) from `approved_executable_count`, and surfaces `G02_LICENSING`, `CLINICAL_REVIEWER_AVAILABILITY`, and `RO_CORPUS_THRESHOLD` blocked gates honestly.

## Protocol Impact

- [x] None — aligns with Frozen Research Protocol v1.0
