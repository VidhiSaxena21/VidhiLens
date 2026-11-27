# VidhiLens — Phase 8: Performance & Storage Analysis (Expanded Corpus v2)

**Measurement Date:** 2026-11-27  
**Corpus Scale:** 69 unique judgments, 2,307 paragraph-aligned chunks, 2,307 embeddings (384-dim)

---

## 1. Storage Footprint (Measured)

| Storage Component | Measured Size | Notes |
|---|---:|---|
| Local PDF Storage | 0.00 MB | All PDFs streamed in-memory from AWS S3 |
| Corpus JSON (`data/interim/corpus/`) | 5.08 MB | 69 cleaned & segmented JSON files |
| PostgreSQL Total DB (`vidhilens`) | 35 MB | Full database including indexes |
| — `judgments` table | 152 kB | 69 judgment metadata rows + GIN title index |
| — `judgment_versions` table | 2,448 kB | 69 full cleaned texts + SHA-256 hashes |
| — `judgment_chunks` table | 16 MB | 2,307 chunks + stored `tsvector` + GIN index |
| — `chunk_embeddings` table | 8,608 kB | 2,307 × 384-dim `vector` + HNSW index (`m=16`, `ef_construction=64`) |

---

## 2. Embedding Generation Throughput (Measured)

- **Model:** `BAAI/bge-small-en-v1.5` (384 dimensions, normalized cosine vectors, CPU inference, `batch_size=32`)
- **New Chunks Embedded:** 2,190 chunks
- **Total Encoding Time:** 170.82 seconds
- **Throughput:** 12.8 chunks/sec (~78 ms/chunk on CPU)

---

## 3. Query Retrieval Latency (Measured)

Measured across 5 representative legal queries × 3 runs each (`k_candidates=30`, `top_judgments=10`, after model warm-up):

| Retrieval Mode | Median Latency (ms) | 35-Query Eval Avg Latency (ms) |
|---|---:|---:|
| `keyword` (PostgreSQL FTS GIN) | 61.50 ms | 66.50 ms |
| `dense` (pgvector HNSW) | 46.21 ms | 44.20 ms |
| `hybrid` (FTS + Dense + RRF) | 86.36 ms | 89.70 ms |
| `hybrid_rerank` (RRF + Cross-Encoder `k=30`) | 687.32 ms | 776.90 ms |

### Candidate Depth Latency Scaling (`hybrid_rerank`)
Measured across all 35 queries in `evaluation/run_experiments_v2.py`:
- `k=10`: 259.4 ms avg
- `k=20`: 497.0 ms avg
- `k=30`: 748.7 ms avg
- `k=50`: 1,175.6 ms avg

All modes remain well below a 1.5s interactive latency budget at `k=30`, with `hybrid` achieving sub-90 ms median latency.
