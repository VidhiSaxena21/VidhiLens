"""
pipeline/07_embed.py
====================
Stage 4: Batch Vector Embedding Generation & pgvector HNSW Storage
Model: BAAI/bge-small-en-v1.5 (384-dimensional, normalized cosine vectors)
"""

import time
from pathlib import Path
import numpy as np
import psycopg
from sentence_transformers import SentenceTransformer

DB_URL = "postgresql://vidhi:vidhilens_dev_password@localhost:5432/vidhilens"
MODEL_NAME = "BAAI/bge-small-en-v1.5"


def embed_chunks():
    print("\n" + "=" * 70)
    print("STAGE 4: GENERATING VECTOR EMBEDDINGS (BAAI/bge-small-en-v1.5)")
    print("=" * 70)

    print(f"[*] Loading embedding model: {MODEL_NAME} ...")
    model = SentenceTransformer(MODEL_NAME)
    print(f"[+] Model loaded. Max sequence length: {model.max_seq_length}, Dim: {model.get_sentence_embedding_dimension()}")

    conn = psycopg.connect(DB_URL)
    with conn.cursor() as cur:
        # 1. Fetch model ID
        cur.execute("SELECT id FROM embedding_models WHERE name = %s;", (MODEL_NAME,))
        model_id = cur.fetchone()[0]

        # 2. Select chunks needing embedding
        cur.execute(
            """
            SELECT c.id, c.chunk_text
            FROM judgment_chunks c
            LEFT JOIN chunk_embeddings e ON c.id = e.chunk_id AND e.model_id = %s
            WHERE e.id IS NULL
            ORDER BY c.id;
            """,
            (model_id,),
        )
        rows = cur.fetchall()
        print(f"[*] Found {len(rows)} chunks needing embeddings.")

        if not rows:
            print("[+] All chunks already have embeddings. Nothing to do.")
            conn.close()
            return

        chunk_ids = [r[0] for r in rows]
        texts = [r[1] for r in rows]

        # 3. Batch encode (batch_size=32 for CPU stability)
        batch_size = 32
        print(f"[*] Generating normalized embeddings in batches of {batch_size}...")
        start_time = time.time()
        
        vectors = model.encode(texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=True)
        elapsed = time.time() - start_time
        print(f"[+] Computed {len(vectors)} vectors in {elapsed:.2f}s ({len(vectors)/elapsed:.1f} chunks/sec)")

        # 4. Insert into chunk_embeddings
        print("[*] Storing embeddings into PostgreSQL (chunk_embeddings table)...")
        inserted = 0
        for cid, vec in zip(chunk_ids, vectors):
            vec_list = vec.tolist()
            cur.execute(
                """
                INSERT INTO chunk_embeddings (chunk_id, model_id, embedding)
                VALUES (%s, %s, %s::vector)
                ON CONFLICT (chunk_id, model_id) DO UPDATE SET embedding = EXCLUDED.embedding;
                """,
                (cid, model_id, str(vec_list)),
            )
            inserted += 1

        conn.commit()
        print(f"[+] Successfully stored {inserted} embeddings!")

    conn.close()
    print("=" * 70 + "\n")


if __name__ == "__main__":
    embed_chunks()
