"""
apps/ml-service/app/retrieval/fusion.py
=======================================
Stage 5: Reciprocal Rank Fusion (RRF)
Combines ranked lists from heterogeneous retrieval methods (Dense Vector + Keyword FTS)
Formula: RRF_score(chunk) = SUM( 1.0 / (k + rank) ) across all retrieval lists.
"""

from typing import Any


def rrf(
    result_lists: list[list[dict[str, Any]]],
    k: int = 60,
    top_n: int = 50,
) -> list[dict[str, Any]]:
    """
    Fuses multiple ranked candidate lists into a single ranked list using RRF.
    """
    scores: dict[int, float] = {}
    items: dict[int, dict[str, Any]] = {}
    sources: dict[int, list[str]] = {}

    for results in result_lists:
        for rank, item in enumerate(results, start=1):
            cid = item["chunk_id"]
            method = item.get("retrieval_method", "unknown")

            scores[cid] = scores.get(cid, 0.0) + (1.0 / (k + rank))
            if cid not in items:
                items[cid] = item
            
            sources.setdefault(cid, []).append(f"{method}(rank={rank})")

    # Sort descending by fused RRF score
    ranked_cids = sorted(scores.keys(), key=lambda c: scores[c], reverse=True)[:top_n]

    fused_results = []
    for c in ranked_cids:
        merged_item = dict(items[c])
        merged_item["score"] = round(scores[c], 6)
        merged_item["fused_score"] = round(scores[c], 6)
        merged_item["rank_sources"] = sources.get(c, [])
        merged_item["retrieval_method"] = "hybrid_rrf"
        fused_results.append(merged_item)

    return fused_results
