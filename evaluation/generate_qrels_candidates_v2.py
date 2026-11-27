"""
evaluation/generate_qrels_candidates_v2.py
=========================================
Phase 5: Generate Candidate Relevance Assessments (qrels_candidates_v2.csv)
for Human Review.

Runs all 4 retrieval modes (keyword, dense, hybrid, hybrid_rerank) on queries_v2.jsonl
to surface candidate judgments per query, extracts paragraph references and evidence
snippets, and writes evaluation/qrels_candidates_v2.csv with review_status=PENDING.

IMPORTANT: Machine-suggested candidate_relevance labels are NOT ground truth until
manually reviewed and marked REVIEWED by a human annotator.
"""

import csv
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "apps" / "ml-service"))

from app.retrieval.orchestrator import retrieve

QUERIES_V2_PATH = Path("evaluation/queries_v2.jsonl")
ORIG_QRELS_PATH = Path("evaluation/qrels.jsonl")
OUT_CSV_PATH = Path("evaluation/qrels_candidates_v2.csv")

MODES = ["keyword", "dense", "hybrid", "hybrid_rerank"]


def load_queries(path: Path) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_orig_qrels(path: Path) -> dict[tuple[str, str], int]:
    if not path.exists():
        return {}
    mapping = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                d = json.loads(line)
                mapping[(d["query_id"], d["judgment_id"])] = int(d["grade"])
    return mapping


def main():
    queries = load_queries(QUERIES_V2_PATH)
    orig_qrels = load_orig_qrels(ORIG_QRELS_PATH)

    print(f"[*] Generating candidate qrels for {len(queries)} queries across {len(MODES)} modes...")
    rows = []

    for idx, q in enumerate(queries, 1):
        qid = q["query_id"]
        qtext = q["query"]
        qtype = q.get("query_type", "")

        candidates: dict[str, dict] = {}

        for mode in MODES:
            res = retrieve(query=qtext, mode=mode, k_candidates=30, top_judgments=5)
            for rank, j in enumerate(res["judgments"], start=1):
                jid = j["judgment_id"]
                entry = candidates.setdefault(
                    jid,
                    {
                        "title": j.get("title", jid),
                        "methods": [],
                        "best_rank": rank,
                        "para_refs": set(),
                        "snippet": "",
                        "top_score": j.get("score", 0.0),
                    },
                )
                entry["methods"].append(f"{mode}@{rank}")
                entry["best_rank"] = min(entry["best_rank"], rank)
                for ev in j.get("evidence", [])[:2]:
                    entry["para_refs"].add(f"p.{ev['para_start']}-{ev['para_end']}")
                    if not entry["snippet"] and ev.get("text"):
                        clean_snip = " ".join(ev["text"].split())
                        entry["snippet"] = clean_snip[:240] + ("..." if len(clean_snip) > 240 else "")

        # Sort candidates by number of modes that found them, then best rank
        sorted_cands = sorted(
            candidates.items(),
            key=lambda kv: (-len(kv[1]["methods"]), kv[1]["best_rank"]),
        )

        for jid, info in sorted_cands[:8]:
            # Preliminary machine-suggested score (NOT ground truth)
            if qtype == "no_relevant_expected":
                suggested_rel = 0
            elif (qid, jid) in orig_qrels:
                suggested_rel = orig_qrels[(qid, jid)]
            elif len(info["methods"]) >= 3 and info["best_rank"] <= 2:
                suggested_rel = 2
            elif len(info["methods"]) >= 2:
                suggested_rel = 1
            else:
                suggested_rel = 0

            rows.append({
                "query_id": qid,
                "query_text": qtext,
                "query_type": qtype,
                "judgment_id": jid,
                "judgment_title": info["title"],
                "candidate_relevance": suggested_rel,
                "evidence_paragraph_refs": "; ".join(sorted(info["para_refs"])),
                "evidence_snippet": info["snippet"],
                "retrieval_method_found_by": "; ".join(info["methods"]),
                "review_status": "PENDING",
            })

        print(f"  [{idx}/{len(queries)}] {qid} ({qtype}): {len(sorted_cands[:8])} candidates")

    OUT_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "query_id",
        "query_text",
        "query_type",
        "judgment_id",
        "judgment_title",
        "candidate_relevance",
        "evidence_paragraph_refs",
        "evidence_snippet",
        "retrieval_method_found_by",
        "review_status",
    ]
    with open(OUT_CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n[+] Wrote {len(rows)} candidate rows to {OUT_CSV_PATH} (all marked review_status=PENDING)")


if __name__ == "__main__":
    main()
