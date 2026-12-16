# Sprint 06 Exit Review

- **Date**: 2026-12-16
- **Baseline**: Frozen Research Protocol v1.0 + [ADR-0005](../adr/0005-sprint6-version-bound-hybrid-retrieval.md)

## 1. Deliverables & Evidence
- **S06-T01**: `run_ingestion_pipeline` ingested 3,383 chunks (`G01`: 1,479, `G03`: 880, `G04`: 885, `G05`: 139; `G02` excluded).
- **S06-T02**: PostgreSQL FTS + `pgvector` + RRF (`top_k=5`) implemented with strict version filtering.
- **S06-T03**: Gate G6 report ([S06-T03-retrieval-eval-report.md](S06-T03-retrieval-eval-report.md)) — `source_version_accuracy = 1.0`, `Recall@5 = 0.5` (FTS-only).
- **S06-T04**: `as_of_hybrid_search` prevents future guideline versions from being retrieved for earlier assessments and records `eligibility_reason`.

## 2. Unfinished Work Carried Forward
- Configure a pinned embedding model to populate `guideline_chunks.embedding` and activate `pgvector` similarity search.
- `RO_CORPUS_THRESHOLD` (`0 / 60` reviewed ROs) and `G02_LICENSING` remain open.
