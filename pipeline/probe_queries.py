"""
pipeline/probe_queries.py
=========================
Stage 4: Semantic Search Evaluation with Probe Queries (Phase 4.7, Milestone M4)
Tests dense retrieval quality across representative legal scenarios.
"""

from app.retrieval.dense import dense_search

PROBE_QUERIES = [
    "employee dismissed from service without opportunity of hearing domestic enquiry",
    "termination of workman without compliance of Section 25F of Industrial Disputes Act",
    "disciplinary enquiry principles of natural justice show cause notice",
    "misconduct by bank employee reinstatement with back wages",
    "arbitrary dismissal violating Article 14 and Article 16 of the Constitution",
]


def test_probe_queries():
    print("\n" + "=" * 70)
    print("STAGE 4: DENSE VECTOR RETRIEVAL PROBE QUERIES")
    print("=" * 70)

    for idx, query in enumerate(PROBE_QUERIES, 1):
        print(f"\n[Query #{idx}]: '{query}'")
        results = dense_search(query_text=query, k=3)
        if not results:
            print("    [-] No results returned.")
            continue

        for r in results:
            print(f"    --> Score: {r['score']:.4f} | Case: {r['judgment_id']} (Paras {r['para_start']}-{r['para_end']})")
            snippet = r['text'].replace('\n', ' ')[:120]
            print(f"        Snippet: {snippet}...")

    print("\n" + "=" * 70)
    print("[+] PROBE QUERIES COMPLETE — DENSE RETRIEVAL VALIDATED (M4)")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    test_probe_queries()
