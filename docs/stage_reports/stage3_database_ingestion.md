# Stage 3 Completion Report — Database, Ingestion and Chunking
## VidhiLens: Semantic Retrieval and Argument-Aware Ranking of Indian Legal Precedents

| Field | Detail |
|---|---|
| **Stage** | 3 — Database, Ingestion and Chunking |
| **Target Week** | Week 4 |
| **Milestone** | M3 |
| **Status** | ✅ Complete |
| **Phases Completed** | 8 / 8 (100%) |
| **Git Tag** | `m3` |

---

## What This Stage Did

Stage 3 designed and applied the PostgreSQL database schema, ingested all 6 extracted judgments, implemented paragraph-aligned chunking for retrieval, and built the full-text search (tsvector) GIN index.

---

## Database Schema

Two SQL migrations were applied:

### Migration 001 — Core Schema (`db/migrations/001_core_schema.sql`)

```sql
-- Core judgment record
CREATE TABLE judgments (
    id            SERIAL PRIMARY KEY,
    judgment_id   TEXT UNIQUE NOT NULL,
    title         TEXT,
    bench         TEXT,
    appeal_no     TEXT,
    court_id      TEXT DEFAULT 'SC',
    decision_date DATE,
    source_url    TEXT,
    raw_sha256    TEXT,
    licence       TEXT DEFAULT 'CC-BY-4.0',
    attribution   TEXT,
    created_at    TIMESTAMPTZ DEFAULT NOW()
);

-- Versioned extracted text (supports re-extraction)
CREATE TABLE judgment_versions (
    id          SERIAL PRIMARY KEY,
    judgment_id INTEGER REFERENCES judgments(id) ON DELETE CASCADE,
    clean_text  TEXT NOT NULL,
    char_count  INTEGER,
    para_count  INTEGER,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- Paragraph-aligned retrieval chunks with live tsvector for FTS
CREATE TABLE judgment_chunks (
    id          SERIAL PRIMARY KEY,
    judgment_id INTEGER REFERENCES judgments(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    para_start  INTEGER NOT NULL,
    para_end    INTEGER NOT NULL,
    text        TEXT NOT NULL,
    tsv         TSVECTOR GENERATED ALWAYS AS
                    (to_tsvector('english', text)) STORED,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_chunks_tsv ON judgment_chunks USING GIN (tsv);
```

### Migration 002 — Embeddings Schema (`db/migrations/002_embeddings.sql`)

```sql
CREATE TABLE embedding_models (
    id           SERIAL PRIMARY KEY,
    name         TEXT UNIQUE NOT NULL,
    dimension    INTEGER NOT NULL,
    query_prefix TEXT DEFAULT ''
);

CREATE TABLE chunk_embeddings (
    id        SERIAL PRIMARY KEY,
    chunk_id  INTEGER REFERENCES judgment_chunks(id) ON DELETE CASCADE,
    model_id  INTEGER REFERENCES embedding_models(id),
    embedding VECTOR(384) NOT NULL,
    UNIQUE (chunk_id, model_id)
);

CREATE INDEX idx_chunk_emb_hnsw ON chunk_embeddings
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
```

---

## Chunking Strategy

**Why chunk paragraphs rather than fixed token windows?**
Legal judgment paragraphs are the natural unit of legal reasoning. Each paragraph typically contains one complete argument, holding, or finding. Using paragraph boundaries:
- Preserves semantic coherence (a half-paragraph is not a legal argument).
- Makes evidence citations meaningful (can say "paragraphs 12–14 of the judgment").
- Avoids splitting statute citations or holdings across chunk boundaries.

**Chunking algorithm (`pipeline/chunking.py`):**
```python
def chunk_judgment(paragraphs: list[str],
                   chunk_size: int = 3,
                   overlap: int = 1) -> list[dict]:
    """
    Sliding window over paragraphs.
    chunk_size=3: group 3 consecutive paragraphs per chunk.
    overlap=1: each chunk shares 1 paragraph with the next.
    """
```

**Chunk size selection rationale:**
- 3 paragraphs ≈ 350–600 tokens, within BAAI/bge-small-en-v1.5's 512-token limit.
- 1-paragraph overlap ensures a holding that spans two chunks is retrievable from either.

---

## Ingestion Pipeline

`pipeline/05_ingest.py` performs:
1. Streams judgment text from `judgment_versions` table.
2. Splits into paragraph-aligned chunks.
3. Inserts each chunk as a row in `judgment_chunks`.
4. The `tsvector` column auto-populates (GENERATED ALWAYS AS).
5. Verifies GIN index exists and is active.

---

## Database Statistics After Ingestion

| Table | Rows |
|---|---|
| `judgments` | **6** |
| `judgment_versions` | **6** (one per judgment) |
| `judgment_chunks` | **117** |
| `embedding_models` | **1** (`BAAI/bge-small-en-v1.5`) |
| `chunk_embeddings` | **117** (added in Stage 4) |

**GIN tsvector index:** `idx_chunks_tsv` on `judgment_chunks(tsv)` — enables sub-second full-text search over entire corpus.

---

## Key Files Created

| File | Purpose |
|---|---|
| `db/migrations/001_core_schema.sql` | Core judgments + chunks schema |
| `db/migrations/002_embeddings.sql` | embedding_models + chunk_embeddings + HNSW index |
| `pipeline/03_migrate.py` | Applies migrations via psycopg3 |
| `pipeline/chunking.py` | Sliding-window paragraph chunking |
| `pipeline/05_ingest.py` | Ingestion pipeline (extract → chunk → insert) |
| `pipeline/test_db.py` | Schema verification script |

---

## Milestone M3 Checklist

- [x] Both SQL migrations applied and verified.
- [x] pgvector extension active (`SELECT '[1,2,3]'::vector` returns `[1,2,3]`).
- [x] 6 judgments ingested with provenance metadata.
- [x] 117 paragraph-aligned chunks created.
- [x] GIN tsvector index built on `judgment_chunks`.
- [x] HNSW vector index built on `chunk_embeddings` (populated in Stage 4).
- [x] Cascading deletes verified (deleting a judgment deletes its chunks and embeddings).
- [x] `m3` git tag created.

---

## Schema Design Decisions

| Decision | Rationale |
|---|---|
| `GENERATED ALWAYS AS` tsvector | Keeps FTS index automatically in sync — no manual update needed after re-ingestion |
| Separate `embedding_models` table | Allows re-embedding with a different model without touching the schema; `chunk_id + model_id` unique constraint prevents duplicates |
| `ON DELETE CASCADE` on chunks and embeddings | Ensures no orphaned vector data if a judgment is replaced or removed |
| HNSW `m=16, ef_construction=64` | Recommended defaults for pgvector; `m=16` gives good recall/speed tradeoff at this corpus scale |
