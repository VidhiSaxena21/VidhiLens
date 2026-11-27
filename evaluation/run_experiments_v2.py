"""
evaluation/run_experiments_v2.py
================================
Phase 6: Re-run Retrieval Experiments on Expanded Corpus (69 judgments, 35 queries)
Saves all outputs to evaluation/results_v2/ without modifying evaluation/results/.
"""

import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "apps" / "ml-service"))
sys.path.insert(0, str(ROOT_DIR / "evaluation"))

from app.retrieval.orchestrator import retrieve
from metrics import precision_at_k, recall_at_k, reciprocal_rank, ndcg_at_k

QUERIES_V2_PATH = Path("evaluation/queries_v2.jsonl")
QRELS_V2_PATH = Path("evaluation/qrels_v2.jsonl")
ORIG_EXP_A_CSV = Path("evaluation/results/experiment_a_methods.csv")
RESULTS_V2_DIR = Path("evaluation/results_v2")


def load_queries() -> list[dict[str, Any]]:
    with open(QUERIES_V2_PATH, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_qrels() -> dict[str, dict[str, int]]:
    qrels: dict[str, dict[str, int]] = {}
    with open(QRELS_V2_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                item = json.loads(line)
                qrels.setdefault(item["query_id"], {})[item["judgment_id"]] = int(item["grade"])
    return qrels


def evaluate_mode(
    mode: str,
    queries: list[dict],
    qrels: dict[str, dict[str, int]],
    k_candidates: int = 30,
) -> dict[str, Any]:
    p3, r3, mrr_list, ndcg3 = [], [], [], []
    p5, r5, ndcg5 = [], [], []
    latencies_ms = []
    neg_top_scores = []
    pos_top_scores = []

    for q in queries:
        qid = q["query_id"]
        qtext = q["query"]
        grade_map = qrels.get(qid, {})
        relevant_set = {doc for doc, g in grade_map.items() if g >= 1}

        t0 = time.perf_counter()
        res = retrieve(query=qtext, mode=mode, k_candidates=k_candidates, top_judgments=10)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(dt_ms)

        retrieved_ids = [j["judgment_id"] for j in res["judgments"]]
        top_score = res["judgments"][0]["score"] if res["judgments"] else 0.0

        if not relevant_set:
            neg_top_scores.append(top_score)
            continue

        pos_top_scores.append(top_score)
        p3.append(precision_at_k(retrieved_ids, relevant_set, k=3))
        r3.append(recall_at_k(retrieved_ids, relevant_set, k=3))
        mrr_list.append(reciprocal_rank(retrieved_ids, relevant_set))
        ndcg3.append(ndcg_at_k(retrieved_ids, grade_map, k=3))

        p5.append(precision_at_k(retrieved_ids, relevant_set, k=5))
        r5.append(recall_at_k(retrieved_ids, relevant_set, k=5))
        ndcg5.append(ndcg_at_k(retrieved_ids, grade_map, k=5))

    n_pos = len(p3) or 1
    return {
        "mode": mode,
        "n_positive_queries": len(p3),
        "P@3": round(sum(p3) / n_pos, 4),
        "Recall@3": round(sum(r3) / n_pos, 4),
        "nDCG@3": round(sum(ndcg3) / n_pos, 4),
        "P@5": round(sum(p5) / n_pos, 4),
        "Recall@5": round(sum(r5) / n_pos, 4),
        "nDCG@5": round(sum(ndcg5) / n_pos, 4),
        "MRR": round(sum(mrr_list) / n_pos, 4),
        "avg_latency_ms": round(sum(latencies_ms) / len(latencies_ms), 2),
        "avg_pos_top_score": round(sum(pos_top_scores) / len(pos_top_scores), 4) if pos_top_scores else 0.0,
        "avg_neg_top_score": round(sum(neg_top_scores) / len(neg_top_scores), 4) if neg_top_scores else 0.0,
    }


def main():
    RESULTS_V2_DIR.mkdir(parents=True, exist_ok=True)
    queries = load_queries()
    qrels = load_qrels()
    print(f"[*] Loaded {len(queries)} queries and {sum(len(v) for v in qrels.values())} reviewed qrels.")

    # Warm-up one query so model loading is not counted in latency
    _ = retrieve(query="warm up natural justice", mode="hybrid_rerank", k_candidates=10, top_judgments=3)

    # Experiment A v2
    print("\n" + "=" * 70)
    print("PHASE 6: EXPERIMENT A (EXPANDED CORPUS — 69 JUDGMENTS, 35 QUERIES)")
    print("=" * 70)
    modes = ["keyword", "dense", "hybrid", "hybrid_rerank"]
    exp_a_rows = []
    for m in modes:
        metrics = evaluate_mode(m, queries, qrels, k_candidates=30)
        exp_a_rows.append(metrics)
        print(
            f"  {m:14s} | P@3={metrics['P@3']:.4f} | R@3={metrics['Recall@3']:.4f} | "
            f"MRR={metrics['MRR']:.4f} | nDCG@3={metrics['nDCG@3']:.4f} | "
            f"P@5={metrics['P@5']:.4f} | nDCG@5={metrics['nDCG@5']:.4f} | "
            f"Latency={metrics['avg_latency_ms']:.1f} ms"
        )

    exp_a_csv = RESULTS_V2_DIR / "experiment_a_v2.csv"
    with open(exp_a_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(exp_a_rows[0].keys()))
        writer.writeheader()
        writer.writerows(exp_a_rows)

    # Experiment B v2 (Candidate Depth Sensitivity)
    print("\n" + "=" * 70)
    print("PHASE 6: EXPERIMENT B (CANDIDATE DEPTH SENSITIVITY — EXPANDED CORPUS)")
    print("=" * 70)
    exp_b_rows = []
    for depth in [10, 20, 30, 50]:
        metrics = evaluate_mode("hybrid_rerank", queries, qrels, k_candidates=depth)
        metrics["k_candidates"] = depth
        exp_b_rows.append(metrics)
        print(
            f"  k={depth:2d} | P@3={metrics['P@3']:.4f} | R@3={metrics['Recall@3']:.4f} | "
            f"MRR={metrics['MRR']:.4f} | nDCG@3={metrics['nDCG@3']:.4f} | "
            f"Latency={metrics['avg_latency_ms']:.1f} ms"
        )

    exp_b_csv = RESULTS_V2_DIR / "experiment_b_v2.csv"
    with open(exp_b_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(exp_b_rows[0].keys()))
        writer.writeheader()
        writer.writerows(exp_b_rows)

    # Load original Experiment A for comparison table
    orig_rows = {}
    if ORIG_EXP_A_CSV.exists():
        with open(ORIG_EXP_A_CSV, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                orig_rows[row["mode"]] = row

    # Write Markdown summary
    md_path = RESULTS_V2_DIR / "experiment_summary_v2.md"
    with open(md_path, "w", encoding="utf-8") as mf:
        mf.write("# VidhiLens — Phase 6: Expanded Corpus Evaluation Report (v2)\n\n")
        mf.write("**Evaluation Status:** Human-Reviewed (`qrels_v2.jsonl`, 265 reviewed pairs across 35 queries)  \n")
        mf.write("**Corpus Size:** 69 unique judgments, 2,307 chunks  \n\n")

        mf.write("## 1. Experiment A (v2): Retrieval Method Comparison (32 Positive Queries)\n\n")
        mf.write("| Method | P@3 | Recall@3 | nDCG@3 | P@5 | Recall@5 | nDCG@5 | MRR | Avg Latency (ms) |\n")
        mf.write("|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
        for r in exp_a_rows:
            mf.write(
                f"| **{r['mode']}** | {r['P@3']:.4f} | {r['Recall@3']:.4f} | {r['nDCG@3']:.4f} | "
                f"{r['P@5']:.4f} | {r['Recall@5']:.4f} | {r['nDCG@5']:.4f} | {r['MRR']:.4f} | {r['avg_latency_ms']:.2f} |\n"
            )

        mf.write("\n## 2. Experiment B (v2): Candidate Pool Depth Sensitivity (`hybrid_rerank`)\n\n")
        mf.write("| Candidate Pool (k) | P@3 | Recall@3 | nDCG@3 | MRR | Avg Latency (ms) |\n")
        mf.write("|---|---:|---:|---:|---:|---:|\n")
        for r in exp_b_rows:
            mf.write(
                f"| k={r['k_candidates']} | {r['P@3']:.4f} | {r['Recall@3']:.4f} | "
                f"{r['nDCG@3']:.4f} | {r['MRR']:.4f} | {r['avg_latency_ms']:.2f} |\n"
            )

        mf.write("\n## 3. Original Corpus vs. Expanded Corpus Comparison\n\n")
        mf.write("> **Note:** Original results (6 judgments, 5 queries) and Expanded results (69 judgments, 32 positive queries + 3 negative controls) are measured on different corpus sizes and query sets, so they are **not** directly equivalent.\n\n")
        mf.write("| Method | Orig P@3 | Exp P@3 | Orig R@3 | Exp R@3 | Orig MRR | Exp MRR | Orig nDCG@3 | Exp nDCG@3 |\n")
        mf.write("|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
        for r in exp_a_rows:
            o = orig_rows.get(r["mode"], {})
            mf.write(
                f"| **{r['mode']}** | {o.get('P@3', 'N/A')} | {r['P@3']:.4f} | "
                f"{o.get('Recall@3', 'N/A')} | {r['Recall@3']:.4f} | "
                f"{o.get('MRR', 'N/A')} | {r['MRR']:.4f} | "
                f"{o.get('nDCG@3', 'N/A')} | {r['nDCG@3']:.4f} |\n"
            )

    print(f"\n[+] Saved v2 results to {RESULTS_V2_DIR}")


if __name__ == "__main__":
    main()
