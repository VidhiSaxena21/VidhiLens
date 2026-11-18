"""
pipeline/cli_rag.py
===================
Stage 8: End-to-End Command-Line Pipeline with Verified Citations (Milestone M8)
Usage:
    python pipeline/cli_rag.py --query "employee dismissed without opportunity of hearing in domestic enquiry"
"""

import argparse
import json
import sys
from app.verify.rag import synthesize_grounded_answer


def run_cli_rag(query: str, top_k: int = 3):
    print("\n" + "=" * 70)
    print("VIDHILENS: END-TO-END RAG & VERIFIED CITATIONS PIPELINE (M8)")
    print("=" * 70)
    print(f"[*] Query: '{query}'\n")

    res = synthesize_grounded_answer(query=query, top_k=top_k)

    print(res["synthesis"])
    print("-" * 70)
    print(f"Total Authorities Evaluated : {res['total_authorities']}")
    print(f"Supporting Cases Found      : {res['supporting_count']}")
    print(f"Opposing/Adverse Cases Found: {res['opposing_count']}")
    print(f"All Citations Verified      : {'[YES - 100% GROUNDED]' if res['all_citations_verified'] else '[WARNING - PARTIAL]'}")
    print("\n[*] Citation Verification Audit:")
    for audit in res["verification_audit"]:
        v_mark = "VERIFIED" if audit["verified"] else "FAILED"
        print(f"    - {audit['judgment_id']} ({audit['para_range']}) --> [{v_mark}] ({audit['match_type']})")
    print("=" * 70 + "\n")


def main():
    parser = argparse.ArgumentParser(description="End-to-End Grounded RAG Pipeline")
    parser.add_argument(
        "--query",
        type=str,
        default="employee dismissed without opportunity of hearing in domestic enquiry",
        help="Legal query to evaluate",
    )
    parser.add_argument("--top-k", type=int, default=3, help="Top authorities to synthesize")
    args = parser.parse_args()

    run_cli_rag(args.query, args.top_k)


if __name__ == "__main__":
    main()
