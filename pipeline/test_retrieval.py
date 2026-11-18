"""
pipeline/test_retrieval.py
==========================
Stage 5: Retrieval Smoke Test & Latency Profiling (Milestone M5)
Tests all four modes: 'keyword', 'dense', 'hybrid', 'hybrid_rerank'
Outputs latency metrics to evaluation/results/latency.csv
"""

import csv
import time
from pathlib import Path
from app.retrieval.orchestrator import retrieve

TEST_QUERIES = [
    "employee dismissed without opportunity of hearing in domestic enquiry",
    "retrenchment of workman without compliance of Section 25F of Industrial Disputes Act",
    "departmental enquiry violation of principles of natural justice show cause notice",
    "misconduct by bank employee and entitlement to reinstatement with back wages",
]

OUTPUT_CSV = Path("evaluation/results/latency.csv")


def run_tests():
    print("\n" + "=" * 70)
    print("STAGE 5: MULTI-MODE RETRIEVAL TEST & LATENCY BENCHMARK")
    print("=" * 70)

    modes = ["keyword", "dense", "hybrid", "hybrid_rerank"]
    latency_records = []

    for q in TEST_QUERIES:
        print(f"\n[Query]: '{q}'")
        for m in modes:
            start_t = time.perf_counter()
            res = retrieve(query=q, mode=m, k_candidates=20, top_judgments=3)
            elapsed_ms = (time.perf_counter() - start_t) * 1000

            top_j = res["judgments"][0] if res["judgments"] else None
            top_title = (top_j["title"][:40] + "...") if top_j else "No match"
            top_score = top_j["score"] if top_j else 0.0

            print(f"  Mode: {m:14s} | Latency: {elapsed_ms:6.1f} ms | Top: {top_title} (score: {top_score})")

            latency_records.append({
                "query": q,
                "mode": m,
                "latency_ms": round(elapsed_ms, 2),
                "judgments_found": len(res["judgments"]),
                "top_score": top_score,
            })

    # Save to latency.csv
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["query", "mode", "latency_ms", "judgments_found", "top_score"])
        writer.writeheader()
        writer.writerows(latency_records)

    print("\n" + "=" * 70)
    print(f"[+] All 4 modes verified! Latency saved to {OUTPUT_CSV}")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    run_tests()
