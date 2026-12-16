import json
from pathlib import Path

from app.evaluation.retrieval_eval import (
    RetrievalErrorCategory,
    RetrievalEvalQuery,
    evaluate_retrieval_set,
)
from app.services.retrieval.hybrid import RetrievalHit

FIXTURE_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "retrieval_eval_set.json"


def _load_queries() -> list[RetrievalEvalQuery]:
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    return [RetrievalEvalQuery(**q) for q in payload["queries"]]


def test_frozen_eval_set_covers_all_four_categories() -> None:
    queries = _load_queries()
    categories = {q.category for q in queries}
    assert categories == {"exact_term", "paraphrased", "threshold_term", "ambiguous"}


def test_retrieval_eval_wrong_version_counts_as_incorrect() -> None:
    queries = _load_queries()

    def wrong_version_retriever(
        _text: str, gid: str, year: int, _top_k: int
    ) -> list[RetrievalHit]:
        return [
            RetrievalHit(
                chunk_id="wrong-chunk",
                guideline_id=gid,
                version_year=year - 2,  # wrong version!
                pdf_page=1,
                section=None,
                original_text="Initiate SGLT2i in CKD when eGFR >= 20",
                rrf_score=0.03,
            )
        ]

    report = evaluate_retrieval_set(queries, wrong_version_retriever, top_k=5)
    assert report.recall_at_5 == 0.0
    assert report.source_version_accuracy == 0.0
    assert report.error_categories[RetrievalErrorCategory.WRONG_VERSION.value] == len(queries)


def test_retrieval_eval_perfect_recall_at_5() -> None:
    queries = _load_queries()
    by_gid = {q.expected_guideline_id: q for q in queries}

    def exact_retriever(_text: str, gid: str, year: int, _top_k: int) -> list[RetrievalHit]:
        q = by_gid[gid]
        return [
            RetrievalHit(
                chunk_id=q.gold_chunk_id,
                guideline_id=gid,
                version_year=year,
                pdf_page=10,
                section=None,
                original_text=q.gold_span_substring,
                rrf_score=0.05,
            )
        ]

    report = evaluate_retrieval_set(queries, exact_retriever, top_k=5)
    assert report.recall_at_5 == 1.0
    assert report.source_version_accuracy == 1.0
    assert report.failed_queries == []
