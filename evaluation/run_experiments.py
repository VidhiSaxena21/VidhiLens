"""
evaluation/run_experiments.py
=============================
Stage 6: Systematic Information Retrieval Experiments (A & B)
Experiment A: Method Comparison (Keyword vs Dense vs Hybrid RRF vs Hybrid + Cross-Encoder)
Experiment B: Reranker Ablation & Candidate Depth Sensitivity
"""

import csv
import json
from pathlib import Path
from typing import Any

from app.retrieval.orchestrator import retrieve
from metrics import precision_at_k, recall_at_k, reciprocal_rank, ndcg_at_k

QUERIES_PATH = Path("evaluation/queries.jsonl")
QRELS_PATH = Path("evaluation/qrels.jsonl")
RESULTS_DIR = Path("evaluation/results")


def load_queries() -> list[dict[str, Any]]:
    queries = []
    with open(QUERIES_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                queries.append(json.loads(line))
    return queries


def load_qrels() -> dict[str, dict[str, int]]:
    qrels = {}
    with open(QRELS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                item = json.loads(line)
                qid = item["query_id"]
                doc = item["judgment_id"]
                grade = item["grade"]
                qrels.setdefault(qid, {})[doc] = grade
    return qrels


def evaluate_mode(mode: str, queries: list[dict], qrels: dict, k: int = 3, k_candidates: int = 30) -> dict[str, float]:
    p_list, r_list, mrr_list, ndcg_list = [], [], [], []

    for q in queries:
        qid = q["query_id"]
        query_text = q["query"]
        grade_map = qrels.get(qid, {})
        relevant_set = {doc for doc, g in grade_map.items() if g >= 1}

        res = retrieve(query=query_text, mode=mode, k_candidates=k_candidates, top_judgments=10)
        retrieved_ids = [j["judgment_id"] for j in res["judgments"]]

        p_list.append(precision_at_k(retrieved_ids, relevant_set, k=k))
        r_list.append(recall_at_k(retrieved_ids, relevant_set, k=k))
        mrr_list.append(reciprocal_rank(retrieved_ids, relevant_set))
        ndcg_list.append(ndcg_at_k(retrieved_ids, grade_map, k=k))

    n = len(queries)
    return {
        "mode": mode,
        f"P@{k}": round(sum(p_list) / n, 4),
        f"Recall@{k}": round(sum(r_list) / n, 4),
        "MRR": round(sum(mrr_list) / n, 4),
        f"nDCG@{k}": round(sum(ndcg_list) / n, 4),
    }


def run_experiment_a(queries: list[dict], qrels: dict):
    print("\n" + "=" * 70)
    print("STAGE 6: EXPERIMENT A — RETRIEVAL METHOD COMPARISON")
    print("=" * 70)

    modes = ["keyword", "dense", "hybrid", "hybrid_rerank"]
    rows = []
    for m in modes:
        print(f"[*] Evaluating Mode: {m:14s} ...", end=" ", flush=True)
        metrics = evaluate_mode(m, queries, qrels, k=3, k_candidates=30)
        rows.append(metrics)
        print(f"Done! P@3: {metrics['P@3']:.4f} | Recall@3: {metrics['Recall@3']:.4f} | MRR: {metrics['MRR']:.4f} | nDCG@3: {metrics['nDCG@3']:.4f}")

    out_csv = RESULTS_DIR / "experiment_a_methods.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"[+] Saved Experiment A results to {out_csv}")
    return rows


def run_experiment_b(queries: list[dict], qrels: dict):
    print("\n" + "=" * 70)
    print("STAGE 6: EXPERIMENT B — CANDIDATE POOL DEPTH SENSITIVITY")
    print("=" * 70)

    candidate_depths = [10, 20, 30, 50]
    rows = []
    for depth in candidate_depths:
        print(f"[*] Testing candidate depth: k={depth:2d} ...", end=" ", flush=True)
        metrics = evaluate_mode("hybrid_rerank", queries, qrels, k=3, k_candidates=depth)
        metrics["k_candidates"] = depth
        rows.append(metrics)
        print(f"Done! P@3: {metrics['P@3']:.4f} | Recall@3: {metrics['Recall@3']:.4f} | nDCG@3: {metrics['nDCG@3']:.4f}")

    out_csv = RESULTS_DIR / "experiment_b_candidate_depth.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"[+] Saved Experiment B results to {out_csv}")
    return rows


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    queries = load_queries()
    qrels = load_qrels()
    print(f"[*] Loaded {len(queries)} queries and {sum(len(v) for v in qrels.values())} relevance judgments.")

    exp_a_results = run_experiment_a(queries, qrels)
    exp_b_results = run_experiment_b(queries, qrels)

    # Generate Markdown Summary
    md_path = RESULTS_DIR / "experiment_summary.md"
    with open(md_path, "w", encoding="utf-8") as mf:
        mf.write("# VidhiLens Stage 6: Retrieval Evaluation Benchmark Report\n\n")
        mf.write("## Experiment A: Method Comparison (Top-3 Benchmark)\n\n")
        mf.write("| Method | Precision@3 | Recall@3 | MRR | nDCG@3 |\n|---|:---:|:---:|:---:|:---:|\n")
        for r in exp_a_results:
            mf.write(f"| **{r['mode']}** | {r['P@3']:.4f} | {r['Recall@3']:.4f} | {r['MRR']:.4f} | {r['nDCG@3']:.4f} |\n")
        
        mf.write("\n## Experiment B: Candidate Depth Sensitivity (Hybrid + Reranker)\n\n")
        mf.write("| Candidate Pool (k) | Precision@3 | Recall@3 | MRR | nDCG@3 |\n|---|:---:|:---:|:---:|:---:|\n")
        for r in exp_b_results:
            mf.write(f"| k={r['k_candidates']} | {r['P@3']:.4f} | {r['Recall@3']:.4f} | {r['MRR']:.4f} | {r['nDCG@3']:.4f} |\n")

    print(f"\n[+] Full Benchmark Report generated at {md_path}")


if __name__ == "__main__":
    main()
