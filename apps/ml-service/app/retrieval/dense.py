"""
apps/ml-service/app/retrieval/dense.py
======================================
Dense Vector Retrieval via pgvector Cosine Distance (<=>)
Uses BAAI/bge-small-en-v1.5 with recommended retrieval query prefix.
"""

from typing import Any
import psycopg
from sentence_transformers import SentenceTransformer

DB_URL = "postgresql://vidhi:vidhilens_dev_password@localhost:5432/vidhilens"
MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

_model_instance = None


def get_model() -> SentenceTransformer:
    global _model_instance
    if _model_instance is None:
        _model_instance = SentenceTransformer(MODEL_NAME)
    return _model_instance


def dense_search(
    query_text: str,
    k: int = 10,
    filters: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """
    Performs cosine similarity search over chunk_embeddings.
    Formula: similarity = 1 - (embedding <=> qvec)
    """
    if not query_text or not query_text.strip():
        return []

    model = get_model()
    # Add BGE query prefix as prescribed by model documentation
    formatted_query = f"{QUERY_PREFIX}{query_text.strip()}"
    qvec = model.encode(formatted_query, normalize_embeddings=True).tolist()

    conn = psycopg.connect(DB_URL)
    with conn.cursor() as cur:
        # Fetch model ID
        cur.execute("SELECT id FROM embedding_models WHERE name = %s;", (MODEL_NAME,))
        model_id_row = cur.fetchone()
        if not model_id_row:
            conn.close()
            return []
        model_id = model_id_row[0]

        sql = """
            SELECT c.id AS chunk_id,
                   c.judgment_id,
                   c.chunk_index,
                   c.para_start,
                   c.para_end,
                   1 - (e.embedding <=> %s::vector) AS score,
                   c.chunk_text,
                   j.title,
                   j.bench,
                   j.appeal_no
            FROM chunk_embeddings e
            JOIN judgment_chunks c ON c.id = e.chunk_id
            JOIN judgments j ON j.id = c.judgment_id
            WHERE e.model_id = %s
            ORDER BY e.embedding <=> %s::vector ASC
            LIMIT %s;
        """
        cur.execute(sql, (str(qvec), model_id, str(qvec), k))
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
            "score": round(float(r[5]), 4),
            "text": r[6],
            "title": r[7],
            "bench": r[8],
            "appeal_no": r[9],
        })

    return results
