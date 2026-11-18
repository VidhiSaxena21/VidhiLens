"""
apps/ml-service/app/retrieval/rerank.py
=======================================
Stage 5: Cross-Encoder Neural Reranker
Model: cross-encoder/ms-marco-MiniLM-L-6-v2
Scores query-passage pairs jointly to capture fine-grained legal nuance.
"""

from typing import Any
from sentence_transformers import CrossEncoder

RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
_reranker_instance = None


def get_reranker() -> CrossEncoder:
    global _reranker_instance
    if _reranker_instance is None:
        _reranker_instance = CrossEncoder(RERANKER_MODEL)
    return _reranker_instance


def rerank(
    query_text: str,
    candidates: list[dict[str, Any]],
    top_n: int = 20,
) -> list[dict[str, Any]]:
    """
    Reranks candidates using a joint query-document cross-encoder.
    """
    if not candidates or not query_text:
        return candidates

    reranker = get_reranker()

    # Prepare (query, text) pairs (truncate long chunk texts if needed)
    pairs = [(query_text, cand.get("text", "")[:1000]) for cand in candidates]

    raw_scores = reranker.predict(pairs)

    reranked = []
    for cand, score in zip(candidates, raw_scores):
        updated = dict(cand)
        updated["rerank_score"] = round(float(score), 4)
        updated["score"] = round(float(score), 4)
        updated["retrieval_method"] = "hybrid_rerank"
        reranked.append(updated)

    # Sort descending by cross-encoder score
    reranked.sort(key=lambda x: x["score"], reverse=True)
    return reranked[:top_n]
