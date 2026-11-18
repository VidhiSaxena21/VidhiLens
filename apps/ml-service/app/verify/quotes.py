"""
apps/ml-service/app/verify/quotes.py
===================================
Stage 8: Quote & Citation Verification Module
Ensures no LLM hallucinations: validates that quoted legal text
exists verbatim or near-verbatim in the underlying corpus document.
"""

import re
from typing import Any
import psycopg

DB_URL = "postgresql://vidhi:vidhilens_dev_password@localhost:5432/vidhilens"


def normalize_text(text: str) -> str:
    """Strips formatting, punctuation, and whitespace variations."""
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def verify_quote_in_text(quote: str, source_text: str) -> dict[str, Any]:
    """
    Checks if a quote exists in the source text.
    Returns exact_match (bool), overlap_ratio (float), and verification_status.
    """
    if not quote or not source_text:
        return {"verified": False, "exact_match": False, "overlap_ratio": 0.0, "reason": "empty_input"}

    # 1. Exact string search
    if quote in source_text:
        return {
            "verified": True,
            "exact_match": True,
            "overlap_ratio": 1.0,
            "reason": "exact_verbatim_match",
        }

    # 2. Normalized search
    norm_quote = normalize_text(quote)
    norm_source = normalize_text(source_text)

    if norm_quote in norm_source:
        return {
            "verified": True,
            "exact_match": False,
            "overlap_ratio": 1.0,
            "reason": "normalized_whitespace_match",
        }

    # 3. Subsequence word overlap
    q_words = norm_quote.split()
    if not q_words:
        return {"verified": False, "exact_match": False, "overlap_ratio": 0.0, "reason": "empty_quote"}

    matched_words = sum(1 for w in q_words if w in norm_source)
    overlap = matched_words / len(q_words)

    verified = overlap >= 0.85
    return {
        "verified": verified,
        "exact_match": False,
        "overlap_ratio": round(overlap, 4),
        "reason": "high_overlap" if verified else "partial_or_hallucinated",
    }


def verify_quote_against_judgment(judgment_id: str, quote: str) -> dict[str, Any]:
    """
    Queries PostgreSQL for the judgment's clean text and verifies the quote.
    """
    conn = psycopg.connect(DB_URL)
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT clean_text FROM judgment_versions
            WHERE judgment_id = %s
            ORDER BY created_at DESC LIMIT 1;
            """,
            (judgment_id,),
        )
        row = cur.fetchone()
    conn.close()

    if not row:
        return {
            "judgment_id": judgment_id,
            "verified": False,
            "exact_match": False,
            "overlap_ratio": 0.0,
            "reason": "judgment_not_found",
        }

    clean_text = row[0]
    res = verify_quote_in_text(quote, clean_text)
    res["judgment_id"] = judgment_id
    res["quote_length"] = len(quote)
    return res
