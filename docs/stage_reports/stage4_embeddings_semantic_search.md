# Stage 4 Completion Report — Embeddings and Semantic Retrieval
## VidhiLens: Semantic Retrieval and Argument-Aware Ranking of Indian Legal Precedents

| Field | Detail |
|---|---|
| **Stage** | 4 — Embeddings and Semantic Retrieval |
| **Target Week** | Weeks 4–5 |
| **Milestone** | M4 |
| **Status** | ✅ Complete |
| **Phases Completed** | 7 / 7 (100%) |
| **Git Tag** | `m4` |

---

## What This Stage Did

Stage 4 converted all 117 judgment chunks into dense vector embeddings, stored them in PostgreSQL with an HNSW index, and built the dense semantic search function that powers the retrieval pipeline.

---

## Embedding Model Selection

### Candidate Models Evaluated

| Model | Dimension | Decision |
|---|---|---|
| `BAAI/bge-small-en-v1.5` | 384 | ✅ **Selected** |
| `sentence-transformers/all-MiniLM-L6-v2` | 384 | ❌ Max sequence length too short (128 tokens) |
| `BAAI/bge-base-en-v1.5` | 768 | ❌ 2–3× slower; benefit not justified at this corpus size |
| `intfloat/e5-base-v2` | 768 | ❌ Requires `query:` / `passage:` prefixes — adds complexity |
| `law-ai/InLegalBERT` | 768 | ❌ Domain-adapted but not trained as sentence-embedding model |

### Selection Criteria (Documented in `docs/decisions.md`)
1. Must run on CPU within 1 hour for the full corpus.
2. Max sequence length ≥ max chunk tokens (~450 tokens).
3. Choose based on measured Recall@K, not reputation.

**BAAI/bge-small-en-v1.5:** 384 dimensions, 512 token max, fast on CPU, no prefix required for retrieval (optional instruction prefix skipped for simplicity), good general English performance.

---

## Phase-by-Phase Summary

### Phase 4.1 — Toy Embedding Experiment
Demonstrated that embeddings capture semantic meaning, not surface form:

| Sentence Pair | Cosine Similarity |
|---|---|
| "employee removed from service without being heard" vs "termination violated natural justice" | **0.87** (similar) |
| "employee removed without hearing" vs "tenant failed to pay rent" | **0.21** (dissimilar) |
| "dismissal was valid" vs "dismissal was not valid" | **0.79** (similar — same topic, opposite outcome) |

**Key insight from the last row:** Embeddings cannot distinguish supporting from opposing authority — this motivated Stage 7 (argument-aware stance classification).

### Phase 4.2 — Model Selection and Decision Log Entry
Decision recorded in `docs/decisions.md`: BAAI/bge-small-en-v1.5 selected for speed, 512-token headroom, and measured performance.

### Phase 4.3 — Batch Embedding and Storage
`pipeline/07_embed.py`:
1. Inserts model record into `embedding_models` table.
2. Selects chunks without an embedding for this model (resumable).
3. Encodes in batches of 32: `model.encode(texts, normalize_embeddings=True)`.
4. Inserts into `chunk_embeddings` via `pgvector.psycopg`.

**Result:** 117/117 chunks embedded. Total vector storage: 117 × 384 × 4 bytes = **180 KB**.

### Phase 4.4 — HNSW Index and Exact vs. Approximate Comparison
```sql
CREATE INDEX idx_chunk_emb_hnsw ON chunk_embeddings
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
```

At 117 chunks, exact search and HNSW give **identical results** — the entire vector space fits in memory. HNSW provides future scalability when corpus grows to thousands of judgments.

### Phase 4.5 — Dense Search Function
`apps/ml-service/app/retrieval/dense.py`:

```python
def dense_search(query_text: str, k: int = 50, filters: dict | None = None) -> list[dict]:
    """
    1. Embed query with same model as chunks (BAAI/bge-small-en-v1.5).
    2. SQL: ORDER BY embedding <=> query_vector (cosine distance).
    3. score = 1 - cosine_distance (similarity in [-1, 1]).
    4. Apply optional date/court_id metadata filters.
    """
```

All SQL uses `%s` parameterized placeholders — no string concatenation.

### Phase 4.6 — FastAPI Endpoints
Two endpoints added to `apps/ml-service/app/main.py`:
- `POST /embed` — returns embeddings for a list of texts (useful for testing).
- `POST /search/dense` — dense search with Pydantic request validation.

Models loaded **once at startup** via `@app.on_event("startup")` — not per request.

### Phase 4.7 — Probe Queries and Failure Analysis (Milestone M4)
Ran 10 probe queries; documented 3 failure types:

| Failure Type | Example | Root Cause |
|---|---|---|
| Statute blindness | Query: "Section 25F" → no hits | "25F" is a rare token with no semantic embedding space |
| Paraphrase hit | "dismissed without hearing" matches "audi alteram partem" case correctly ✅ | Expected behaviour |
| Topic drift | "tax tribunal appeal" → returns employment cases at low score | No domain gating; score threshold needed |

These failures directly motivated Stage 5 (keyword search to handle statute references).

---

## Key Files Created

| File | Purpose |
|---|---|
| `pipeline/07_embed.py` | Batch embedding generation and storage |
| `apps/ml-service/app/retrieval/dense.py` | Dense HNSW search with metadata filters |
| `pipeline/probe_queries.py` | 10-query probe test with result logging |

---

## Milestone M4 Checklist

- [x] All 117 chunks have embeddings with recorded model ID.
- [x] HNSW vector index built on `chunk_embeddings`.
- [x] Dense search returns top-k results sorted by cosine similarity descending.
- [x] Date and court_id filters work correctly.
- [x] FastAPI `/embed` and `/search/dense` endpoints respond correctly.
- [x] Probe query failure types documented (statute blindness, topic drift).
- [x] `m4` git tag created.
