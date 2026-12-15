# ADR-0003: Protocol Amendment — Engineering Evaluation Scope (Reduced-Scope Floor)

- **Date**: 2026-12-15
- **Status**: Proposed Amendment to Frozen Research Protocol v1.0
- **Related Issue / Sprint Task**: Sprint 03 Exit / Scope & Reviewer Gate Resolution

## Context

External independent clinical reviewers are not available within the project timeline, and `G02` (ADA Standards of Care 2026) remains `NOT_CLEARED_FOR_TEXT_MINING_ML` pending written ADA permission. Under Frozen Research Protocol v1.0, proceeding without independent clinical review requires an explicit scope amendment rather than silent relaxation of safeguards.

## Decision

1. **Revised Research Scope (Engineering Evaluation Study)**:
   - Reframe ChronicCare from a clinical validation study to an **engineering evaluation study** of deterministic applicability/co-applicability, version-bound retrieval, and item-level verification.
   - **Research Question**: On synthetic patient cases, does a versioned, deterministic applicability and co-applicability pipeline (`P`), supported by version-bound evidence retrieval and item-level verification, produce fewer false-applicable, false-conflict, stale-data-based, and unsupported plan items than RAG-only (`R`) and single-agent (`A`) baselines?
2. **Removal of Clinical Validation Claims**:
   - All clinical validation, clinical effectiveness, and real-world safety claims are **removed**. Results apply strictly to synthetic-case engineering evaluation.
3. **Technical & Source-Based RO Review**:
   - External clinical reviewer requirements are replaced with **documented technical and source-based RO review by the project team** (verifying exact source spans, units, thresholds, and predicate fidelity against the archived guideline PDFs).
4. **Reduced-Scope RO Target**:
   - Adopt the protocol's **reduced-scope floor of minimum 60 reviewed ROs** across cleared sources (`G01`, `G03`, `G04`, `G05`).
5. **Retained Experimental Design & G02 Restriction**:
   - Retain synthetic patient evaluation and planned `P`, `R`, and `A` experimental comparisons.
   - Preserve `G02` (`NOT_CLEARED_FOR_TEXT_MINING_ML`); do not process `G02` without written ADA permission.

## Consequences

- Unblocks Sprint 4+ engineering implementation and comparative evaluation (`P`, `R`, `A`) under an honest, explicitly scoped engineering-evaluation claim set.
- `RO_CORPUS_THRESHOLD` remains open until `>= 60` ROs are curated and technically/source-reviewed.

## Protocol Impact

- [x] Potential impact — formal dated amendment to Frozen Research Protocol v1.0 recorded here.
