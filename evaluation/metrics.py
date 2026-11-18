"""
evaluation/metrics.py
=====================
Stage 6: Information Retrieval Evaluation Metrics
Implements standard IR benchmarks:
- Precision@K
- Recall@K
- Mean Reciprocal Rank (MRR)
- Normalized Discounted Cumulative Gain (nDCG@K)
"""

import math
from typing import Sequence


def precision_at_k(retrieved: Sequence[str], relevant: set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    top_k = retrieved[:k]
    hits = sum(1 for doc in top_k if doc in relevant)
    return hits / k


def recall_at_k(retrieved: Sequence[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    top_k = retrieved[:k]
    hits = sum(1 for doc in top_k if doc in relevant)
    return hits / len(relevant)


def reciprocal_rank(retrieved: Sequence[str], relevant: set[str]) -> float:
    for rank, doc in enumerate(retrieved, start=1):
        if doc in relevant:
            return 1.0 / rank
    return 0.0


def dcg_at_k(retrieved: Sequence[str], grade_map: dict[str, int], k: int) -> float:
    dcg = 0.0
    for rank, doc in enumerate(retrieved[:k], start=1):
        grade = grade_map.get(doc, 0)
        if grade > 0:
            dcg += (2**grade - 1) / math.log2(rank + 1)
    return dcg


def ndcg_at_k(retrieved: Sequence[str], grade_map: dict[str, int], k: int) -> float:
    actual_dcg = dcg_at_k(retrieved, grade_map, k)
    # Ideal ranking
    ideal_order = sorted(grade_map.keys(), key=lambda d: grade_map[d], reverse=True)
    ideal_dcg = dcg_at_k(ideal_order, grade_map, k)
    if ideal_dcg == 0.0:
        return 0.0
    return actual_dcg / ideal_dcg
