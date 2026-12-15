from app.services.retrieval.hybrid import DEFAULT_TOP_K, reciprocal_rank_fusion


def test_rrf_fuses_rankings_and_respects_top_k_5() -> None:
    fts = ["c1", "c2", "c3", "c4", "c5", "c6"]
    vec = ["c3", "c1", "c7", "c2", "c8", "c9"]
    fused = reciprocal_rank_fusion(fts, vec, top_k=DEFAULT_TOP_K)
    assert len(fused) == 5
    # c1 and c3 appear in both top-3s so they lead
    top_ids = [cid for cid, _ in fused]
    assert set(top_ids[:2]) == {"c1", "c3"}
    # Deterministic tie-breaking
    assert fused == reciprocal_rank_fusion(fts, vec, top_k=DEFAULT_TOP_K)


def test_filter_expressions_include_guideline_and_version() -> None:
    from app.services.retrieval.hybrid import hybrid_search
    import inspect

    sig = inspect.signature(hybrid_search)
    assert "guideline_id" in sig.parameters
    assert "version_year" in sig.parameters
    assert sig.parameters["top_k"].default == 5
