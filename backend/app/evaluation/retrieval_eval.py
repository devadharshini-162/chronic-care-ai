from collections import Counter
from collections.abc import Callable
from enum import Enum

from pydantic import BaseModel, Field

from app.services.retrieval.hybrid import RetrievalHit


class RetrievalErrorCategory(str, Enum):
    MISSING_GOLD_SPAN = "MISSING_GOLD_SPAN"
    WRONG_VERSION = "WRONG_VERSION"
    EMPTY_RESULTS = "EMPTY_RESULTS"


class RetrievalEvalQuery(BaseModel):
    query_id: str
    category: str
    query_text: str
    expected_guideline_id: str
    expected_version_year: int
    gold_chunk_id: str
    gold_span_substring: str


class FailedRetrievalQuery(BaseModel):
    query_id: str
    category: str
    error_category: RetrievalErrorCategory
    returned_versions: list[str] = Field(default_factory=list)


class RetrievalEvalReport(BaseModel):
    total_queries: int
    hits_at_k: int
    recall_at_5: float
    source_version_accuracy: float
    failed_queries: list[FailedRetrievalQuery] = Field(default_factory=list)
    error_categories: dict[str, int] = Field(default_factory=dict)


def evaluate_retrieval_set(
    queries: list[RetrievalEvalQuery],
    retrieve_fn: Callable[[str, str, int, int], list[RetrievalHit]],
    *,
    top_k: int = 5,
) -> RetrievalEvalReport:
    """Evaluate Recall@5 and source-version correctness; wrong-version hits count as incorrect."""
    hits_at_k = 0
    version_correct_queries = 0
    failed: list[FailedRetrievalQuery] = []
    errors: Counter[str] = Counter()

    for q in queries:
        results = retrieve_fn(q.query_text, q.expected_guideline_id, q.expected_version_year, top_k)[:top_k]
        if not results:
            errors[RetrievalErrorCategory.EMPTY_RESULTS.value] += 1
            failed.append(
                FailedRetrievalQuery(
                    query_id=q.query_id,
                    category=q.category,
                    error_category=RetrievalErrorCategory.EMPTY_RESULTS,
                )
            )
            continue

        all_versions_match = all(
            r.guideline_id == q.expected_guideline_id and r.version_year == q.expected_version_year
            for r in results
        )
        if all_versions_match:
            version_correct_queries += 1

        matched_gold = any(
            r.guideline_id == q.expected_guideline_id
            and r.version_year == q.expected_version_year
            and (r.chunk_id == q.gold_chunk_id or q.gold_span_substring in r.original_text)
            for r in results
        )
        if matched_gold:
            hits_at_k += 1
        else:
            err = (
                RetrievalErrorCategory.WRONG_VERSION
                if not all_versions_match
                else RetrievalErrorCategory.MISSING_GOLD_SPAN
            )
            errors[err.value] += 1
            failed.append(
                FailedRetrievalQuery(
                    query_id=q.query_id,
                    category=q.category,
                    error_category=err,
                    returned_versions=[f"{r.guideline_id}:{r.version_year}" for r in results],
                )
            )

    total = len(queries)
    return RetrievalEvalReport(
        total_queries=total,
        hits_at_k=hits_at_k,
        recall_at_5=round(hits_at_k / total, 4) if total else 0.0,
        source_version_accuracy=round(version_correct_queries / total, 4) if total else 0.0,
        failed_queries=failed,
        error_categories=dict(errors),
    )
