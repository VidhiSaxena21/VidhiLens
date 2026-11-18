"""
apps/ml-service/app/retrieval/orchestrator.py
=============================================
Stage 5 & 7: Unified Multi-Mode Retrieval Orchestrator with Argument-Aware Stance
Coordinates:
- Modes: 'keyword', 'dense', 'hybrid', 'hybrid_rerank'
- Judgment-level evidence aggregation
- Argument stance classification ('supports', 'opposes', 'neutral') per evidence chunk
"""

from typing import Any
from app.retrieval.dense import dense_search
from app.retrieval.keyword import keyword_search
from app.retrieval.fusion import rrf
from app.retrieval.rerank import rerank
from app.classify.predict import get_classifier


def aggregate_to_judgments(
    chunks: list[dict[str, Any]],
    query: str,
    top_judgments: int = 10,
    evidence_per_judgment: int = 3,
) -> list[dict[str, Any]]:
    """
    Aggregates chunk-level retrieval results into judgment-level authorities
    and enriches evidence with argument-aware stance classifications.
    """
    classifier = get_classifier()
    groups: dict[str, list[dict[str, Any]]] = {}

    for ch in chunks:
        jid = ch["judgment_id"]
        groups.setdefault(jid, []).append(ch)

    judgments = []
    for jid, ch_list in groups.items():
        sorted_chunks = sorted(ch_list, key=lambda x: x["score"], reverse=True)

        best_score = sorted_chunks[0]["score"]
        bonus = sum(c["score"] for c in sorted_chunks[1:3]) * 0.1
        aggregated_score = round(best_score + bonus, 5)

        ref = sorted_chunks[0]

        evidence = []
        stance_votes = {"supports": 0, "opposes": 0, "neutral": 0}

        for c in sorted_chunks[:evidence_per_judgment]:
            stance_info = classifier.classify_passage(query, c["text"])
            st = stance_info["stance"]
            stance_votes[st] += 1

            evidence.append({
                "chunk_id": c["chunk_id"],
                "chunk_index": c["chunk_index"],
                "para_start": c["para_start"],
                "para_end": c["para_end"],
                "score": c["score"],
                "text": c["text"],
                "stance": st,
                "confidence": stance_info["confidence"],
                "rationale": stance_info["rationale"],
            })

        # Predominant stance for the judgment as a whole relative to query
        overall_stance = max(stance_votes, key=stance_votes.get)

        judgments.append({
            "judgment_id": jid,
            "title": ref.get("title", jid),
            "bench": ref.get("bench", ""),
            "appeal_no": ref.get("appeal_no", ""),
            "score": aggregated_score,
            "best_chunk_score": best_score,
            "overall_stance": overall_stance,
            "evidence_count": len(evidence),
            "evidence": evidence,
        })

    judgments.sort(key=lambda j: j["score"], reverse=True)
    return judgments[:top_judgments]


def retrieve(
    query: str,
    mode: str = "hybrid_rerank",
    k_candidates: int = 30,
    top_judgments: int = 10,
    filters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Executes multi-mode retrieval pipeline with argument-aware analysis.
    """
    if mode == "keyword":
        chunks = keyword_search(query, k=k_candidates, filters=filters)
    elif mode == "dense":
        chunks = dense_search(query, k=k_candidates, filters=filters)
    elif mode == "hybrid":
        kw = keyword_search(query, k=k_candidates, filters=filters)
        dn = dense_search(query, k=k_candidates, filters=filters)
        chunks = rrf([kw, dn], k=60, top_n=k_candidates)
    elif mode == "hybrid_rerank":
        kw = keyword_search(query, k=k_candidates, filters=filters)
        dn = dense_search(query, k=k_candidates, filters=filters)
        fused = rrf([kw, dn], k=60, top_n=k_candidates)
        chunks = rerank(query, fused, top_n=k_candidates)
    else:
        raise ValueError(f"Unknown retrieval mode: {mode}")

    judgments = aggregate_to_judgments(chunks, query=query, top_judgments=top_judgments)

    return {
        "query": query,
        "mode": mode,
        "candidate_chunks_evaluated": len(chunks),
        "total_judgments_returned": len(judgments),
        "judgments": judgments,
    }
