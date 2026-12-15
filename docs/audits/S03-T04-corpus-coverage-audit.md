# S03-T04: Corpus Coverage and Quality Audit

- **Date**: 2026-12-15
- **Baseline**: Frozen Research Protocol v1.0 (amended by [ADR-0003](../adr/0003-protocol-amendment-engineering-evaluation-scope.md) — Engineering Evaluation Scope)
- **Status**: **BLOCKED / INCOMPLETE** (0 active ROs vs. 60 reduced-scope minimum; G02 licensing gate open)

## 1. RO Counts vs. Protocol Thresholds

| Metric | Current Count | Protocol Threshold | Status |
| :--- | :---: | :--- | :--- |
| Total RO records in DB (incl. history) | 0 | — | Not yet populated |
| Active ROs (latest version per `ro_id`) | 0 | — | Not yet populated |
| Reviewed ROs (`REVIEWED` + `APPROVED`) | 0 | **60 minimum** (reduced-scope floor per ADR-0003) | **BELOW MINIMUM** |
| Approved & executable ROs | 0 | — | Not yet populated |
| Unresolved ambiguous ROs | 0 | — | Tracked |

## 2. Four-Dimension Coverage Matrix (Guideline × Condition × Category × Status)

**Recommendation-Category Taxonomy** (all categories currently at `0` ROs):
- `Screening & Diagnosis`: `0`
- `Risk Stratification & Monitoring`: `0`
- `Glycemic Management`: `0`
- `Blood Pressure Management`: `0`
- `Cardiorenal / Pharmacotherapy (SGLT2i, RASi, MRA)`: `0`
- `Lifestyle & Self-Management`: `0`

| Guideline | Version | Conditions | Categories | Status Breakdown (`DRAFT` / `REVIEWED` / `NEEDS_CLARIFICATION` / `APPROVED` / `AMBIGUOUS` / `REJECTED`) | Licensing / Mining Status |
| :--- | :---: | :--- | :--- | :---: | :--- |
| `G01` KDIGO CKD | 2024 | CKD | Screening & Diagnosis (`0`), Risk Stratification & Monitoring (`0`), Cardiorenal / Pharmacotherapy (`0`) | `0 / 0 / 0 / 0 / 0 / 0` | `RESEARCH_NON_COMMERCIAL` |
| `G02` ADA Standards of Care | 2026 | T2DM | Glycemic Management (`0`), Blood Pressure Management (`0`), Cardiorenal / Pharmacotherapy (`0`) | `0 / 0 / 0 / 0 / 0 / 0` | **NOT CLEARED FOR TEXT MINING/ML** |
| `G03` AHA/ACC High Blood Pressure | 2025 | HTN | Screening & Diagnosis (`0`), Blood Pressure Management (`0`), Lifestyle & Self-Management (`0`) | `0 / 0 / 0 / 0 / 0 / 0` | `RESEARCH_NON_COMMERCIAL` |
| `G04` KDIGO Diabetes in CKD | 2022 | T2DM + CKD | Glycemic Management (`0`), Risk Stratification & Monitoring (`0`), Cardiorenal / Pharmacotherapy (`0`) | `0 / 0 / 0 / 0 / 0 / 0` | `RESEARCH_NON_COMMERCIAL` |
| `G05` ADA–KDIGO Consensus Report | 2022 | T2DM + CKD | Glycemic Management (`0`), Cardiorenal / Pharmacotherapy (`0`), Lifestyle & Self-Management (`0`) | `0 / 0 / 0 / 0 / 0 / 0` | `RESEARCH_NON_COMMERCIAL` |

## 3. Exclusions, Ambiguities & Source-Span Verification
- **G02 Exclusion**: `G02` contents have not been extracted or processed; text mining/ML remains blocked until written ADA permission is obtained.
- **Unresolved Ambiguities**: `0` recorded so far; ambiguous statements are preserved as `AMBIGUOUS` without forcing executable predicates.
- **Bibliographic Page Checks (Completed)**: Opening bibliographic pages (`PDF p. 1-2`) verified for `G01`, `G03`, `G04`, and `G05` in `data/guidelines/manifest.json` (`verified_at: 2026-12-15`).
- **Recommendation-Level Source-Span Verification (Pending)**: `0` ROs exist in the corpus; recommendation-level source-span verification remains pending until ROs are curated.

## 4. Reviewer-Provenance Limitations & Blocked Gates
- **Reviewer-Provenance Limitations**: `0` ROs have been reviewed, so no RO-level reviewer identities, roles, dates, or review histories are available to audit. Per [ADR-0003](../adr/0003-protocol-amendment-engineering-evaluation-scope.md), external clinical reviewer requirements are replaced by **documented technical and source-based RO review by the project team**, and no clinical validation or safety/effectiveness claims are made.
- **Outstanding Blocked Gates**:
  1. `G02_LICENSING` — Written ADA permission required before processing `G02`.
  2. `RO_CORPUS_THRESHOLD` — `0 / 60` minimum reviewed ROs (reduced-scope floor).

## 5. Unfinished Work Carried Forward
- Curate and technically/source-review ≥ 60 ROs across cleared sources (`G01`, `G03`, `G04`, `G05`).
- Complete recommendation-level source-span spot-checks as ROs are curated.
