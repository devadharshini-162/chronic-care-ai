# ADR-0005: Version-Bound Hybrid Retrieval & As-Of Temporal Filtering

- **Date**: 2026-12-16
- **Status**: Accepted
- **Related Issue / Sprint Task**: Sprint 06 (S06-T01, S06-T02, S06-T03, S06-T04)

## Context

Retrieval must be strictly bound to guideline IDs, versions, and assessment dates, while respecting `G02` licensing restrictions (`NOT_CLEARED_FOR_TEXT_MINING_ML`).

## Decision

1. **Citation-Safe Ingestion (`S06-T01`)**: `run_ingestion_pipeline` extracts/chunks cleared PDFs (`G01`, `G03`, `G04`, `G05` — 3,383 chunks) with reconstructable `char_start`/`char_end` offsets, `section=None` when unavailable, and `G02` excluded.
2. **Hybrid Retrieval (`S06-T02`)**: `hybrid_search` combines PostgreSQL `to_tsquery` FTS and `pgvector` cosine distance via RRF (`top_k=5`) with strict `guideline_id`/`version_year` SQL filters.
3. **Retrieval Evaluation (`S06-T03`)**: `evaluate_retrieval_set` measures `Recall@5` and `source_version_accuracy`, counting wrong-version hits as incorrect.
4. **As-Of Temporal Filtering (`S06-T04`)**: `as_of_hybrid_search` filters `GuidelineSource` by `publication_date <= assessed_as_of.date()` and attaches `eligibility_reason` to every hit.

## Protocol Impact

- [x] None — aligns with Frozen Research Protocol v1.0 and ADR-0003.
