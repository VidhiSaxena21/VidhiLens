"""
evaluation/build_qrels_v2.py
============================
Converts human-reviewed rows in evaluation/qrels_candidates_v2.csv
into evaluation/qrels_v2.jsonl.

Only rows with review_status == 'REVIEWED' are accepted as ground-truth qrels.
"""

import csv
import json
from pathlib import Path

CANDIDATES_CSV = Path("evaluation/qrels_candidates_v2.csv")
QRELS_V2_JSONL = Path("evaluation/qrels_v2.jsonl")


def main():
    if not CANDIDATES_CSV.exists():
        print(f"[-] {CANDIDATES_CSV} not found.")
        return

    reviewed_rows = []
    pending_count = 0

    with open(CANDIDATES_CSV, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            status = row.get("review_status", "").strip().upper()
            if status == "REVIEWED":
                grade = int(row.get("candidate_relevance", 0))
                reviewed_rows.append({
                    "query_id": row["query_id"],
                    "judgment_id": row["judgment_id"],
                    "grade": grade,
                    "review_status": "REVIEWED",
                })
            else:
                pending_count += 1

    if not reviewed_rows:
        print(f"[-] No rows marked REVIEWED yet ({pending_count} rows still PENDING).")
        print("    Please review evaluation/qrels_candidates_v2.csv and set review_status=REVIEWED.")
        return

    with open(QRELS_V2_JSONL, "w", encoding="utf-8") as f:
        for item in reviewed_rows:
            f.write(json.dumps(item) + "\n")

    positive = sum(1 for r in reviewed_rows if r["grade"] >= 1)
    print(f"[+] Wrote {len(reviewed_rows)} reviewed qrels ({positive} positive, {len(reviewed_rows) - positive} non-relevant) to {QRELS_V2_JSONL}")
    if pending_count > 0:
        print(f"[!] Note: {pending_count} rows remain PENDING and were excluded.")


if __name__ == "__main__":
    main()
