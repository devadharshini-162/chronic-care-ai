# S06-T03: Gate G6 Retrieval Evaluation Report

- **Date**: 2026-12-16
- **Fixture Set**: `backend/tests/fixtures/retrieval_eval_set.json` (4 categories: `exact_term`, `paraphrased`, `threshold_term`, `ambiguous`; `G02` excluded per licensing)
- **Primary Metric**: `Recall@5` + `source_version_accuracy` (wrong-version hits counted as incorrect)

## 1. Ingestion Summary (`run_ingestion_pipeline`)
- **Total Chunks Persisted**: `3,383` (`G01`: `1,479`, `G03`: `880`, `G04`: `885`, `G05`: `139`)
- **Excluded Sources**: `G02` (`EXCLUDED_BY_LICENSING`)
- **Missing Pages / Duplicate Spans / Extraction Errors**: `0 / 0 / 0`

## 2. Live `hybrid_search` Evaluation Results (FTS-Only Mode)
> **Note**: Vector retrieval (`pgvector`) is currently **inactive** because `guideline_chunks.embedding` is `NULL` (no local embedding model is configured). The metrics below reflect FTS-only retrieval and do not represent full hybrid retrieval quality.

- **Total Queries**: `4`
- **Hits@5**: `2` (`RET-001`, `RET-003`)
- **Recall@5**: `0.5`
- **Source-Version Accuracy**: `1.0` (zero cross-version leakage)
- **Failed Queries**: `RET-002` (`paraphrased`, `MISSING_GOLD_SPAN`), `RET-004` (`ambiguous`, `MISSING_GOLD_SPAN`)
- **Error Categories**: `{"MISSING_GOLD_SPAN": 2}`

## 3. Gate G6 Status
- **Source-Version Isolation**: **PASS** (`1.0`).
- **Live Corpus Recall@5**: **PARTIAL / OPEN** (`0.5` FTS-only) until a pinned embedding model is configured to activate `pgvector` similarity search.
