"""
apps/ml-service/app/retrieval/keyword.py
========================================
Stage 5: Full-Text Search Retrieval with PostgreSQL GIN tsvector
Includes natural-language query preprocessing into safe boolean tsquery terms.
"""

import re
from typing import Any
import psycopg

DB_URL = "postgresql://vidhi:vidhilens_dev_password@localhost:5432/vidhilens"

# Legal stop-words / noise words to strip for OR-based BM25 full-text queries
STOP_WORDS = {
    "a", "an", "the", "and", "or", "in", "of", "on", "at", "to", "for", "with",
    "by", "from", "as", "is", "was", "are", "were", "be", "been", "being", "have",
    "has", "had", "do", "does", "did", "this", "that", "these", "those", "i",
    "we", "you", "they", "he", "she", "it", "what", "which", "who", "whom", "where",
    "when", "how", "why", "there", "their", "so", "can", "could", "would", "should",
}


def prepare_tsquery(raw_query: str) -> str:
    """
    Converts a natural language query into a sanitized PostgreSQL tsquery.
    Example: 'dismissal of workman without domestic enquiry'
    --> 'dismissal | workman | domestic | enquiry'
    """
    # Keep alphanumeric words, digits and common legal hyphens
    tokens = re.findall(r"[A-Za-z0-9]+", raw_query)
    clean_tokens = [t.lower() for t in tokens if t.lower() not in STOP_WORDS and len(t) > 1]
    
    if not clean_tokens:
        return ""
    
    # Join with OR operator (|) for high recall over passages
    return " | ".join(clean_tokens)


def keyword_search(
    query_text: str,
    k: int = 50,
    filters: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """
    Executes PostgreSQL full-text search against judgment_chunks using GIN indexed `tsv`.
    Returns ranked chunks with normalized FTS rank.
    """
    tsquery_str = prepare_tsquery(query_text)
    if not tsquery_str:
        return []

    conn = psycopg.connect(DB_URL)
    with conn.cursor() as cur:
        sql = """
            SELECT c.id AS chunk_id,
                   c.judgment_id,
                   c.chunk_index,
                   c.para_start,
                   c.para_end,
                   ts_rank(c.tsv, to_tsquery('english', %s)) AS score,
                   c.chunk_text,
                   j.title,
                   j.bench,
                   j.appeal_no
            FROM judgment_chunks c
            JOIN judgments j ON j.id = c.judgment_id
            WHERE c.tsv @@ to_tsquery('english', %s)
            ORDER BY score DESC
            LIMIT %s;
        """
        cur.execute(sql, (tsquery_str, tsquery_str, k))
        rows = cur.fetchall()

    conn.close()

    results = []
    for r in rows:
        results.append({
            "chunk_id": r[0],
            "judgment_id": r[1],
            "chunk_index": r[2],
            "para_start": r[3],
            "para_end": r[4],
            "score": round(float(r[5]), 5),
            "text": r[6],
            "title": r[7],
            "bench": r[8],
            "appeal_no": r[9],
            "retrieval_method": "keyword",
        })

    return results
