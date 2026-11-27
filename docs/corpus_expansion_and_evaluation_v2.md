# VidhiLens — Corpus Expansion, Evaluation Improvement & Re-Experimentation (v2)

**Date:** 2026-11-27  
**Domain:** Supreme Court of India — Employment & Service Law  
**Source Dataset:** AWS Open Data Indian Supreme Court Judgments (`CC-BY-4.0`)

---

## 1. Original vs. Expanded Corpus Summary

| Metric | Original Corpus (v1) | Expanded Corpus (v2) |
|---|---:|---:|
| Unique Judgments | 6 | 69 |
| Years Covered | 2018, 2020, 2024 (3 years) | 2018–2024 (all 7 years) |
| Judgment Chunks | 117 | 2,307 |
| Embeddings (`BAAI/bge-small-en-v1.5`, 384-dim) | 117 | 2,307 |
| Missing Embeddings / Orphan Chunks | 0 / 0 | 0 / 0 |
| Local PDF Disk Footprint | 0.00 MB | 0.00 MB |
| PostgreSQL Database Size | — | 35 MB |
| Evaluation Queries | 5 (`Q1`–`Q5`) | 35 (`Q1`–`Q35`) |
| Human-Reviewed Qrels | 11 | 265 (179 positive, 86 non-relevant) |

---

## 2. Data Selection, Deduplication & Extraction Quality

- **Acquisition (`pipeline/02_expand_corpus.py`):** Streamed candidate English PDFs in-memory from `https://indian-supreme-court-judgments.s3.amazonaws.com/data/pdf/year=YYYY/english/<filename>` across 2018–2024.
- **Candidates Examined:** 432 candidates scanned; 63 new judgments accepted (total 69 with the original 6); 364 rejected as `non_domain` and 1 rejected for `too_few_paragraphs`.
- **Domain Filtering:** Required either ≥1 strong employment-law term (e.g., `industrial disputes act`, `workman`, `article 311`, `domestic enquiry`, `retrenchment`, `back wages`, `compulsory retirement`, `disciplinary proceedings`) plus ≥1 supporting term, or ≥3 supporting employment terms. Excluded noisy standalone abbreviations such as `\bcat\b`.
- **Deduplication:** Checked against existing `file_id`s, SHA-256 PDF hashes, and normalized-text SHA-256 hashes (0 duplicates ingested).
- **Provenance:** Recorded in [data/manifest_v2.csv](file:///e:/Vidhi/VidhiLens/data/manifest_v2.csv) with `CC-BY-4.0` attribution; original [data/manifest.csv](file:///e:/Vidhi/VidhiLens/data/manifest.csv) preserved.
- **Incremental Ingestion (`pipeline/05_ingest_incremental.py`) & Embeddings (`pipeline/07_embed.py`):** Safely skipped the 6 existing judgments, ingested 63 new judgments (+2,190 chunks, +71 statutory links), and generated 2,190 embeddings in 170.82s (12.8 chunks/sec).

---

## 3. Evaluation Query Design & Human-Reviewed Qrels

- **Query Dataset (`evaluation/queries_v2.jsonl`):** Expanded from 5 to 35 queries covering 10 legal search categories: exact statutory terms (`Section 25F`, `Article 311(2)`, `Section 2(s)`), natural-language descriptions, semantic paraphrases, procedural fairness, dismissal/misconduct, domestic enquiry, supporting/adverse precedents, legal principles, and 3 out-of-domain negative controls (`Q33`–`Q35`). Original `evaluation/queries.jsonl` was preserved untouched.
- **Candidate Pooling & Human Review (`evaluation/qrels_candidates_v2.csv` → `evaluation/qrels_v2.jsonl`):**
  - Pooled top-5 judgments per query across all 4 retrieval modes (`keyword`, `dense`, `hybrid`, `hybrid_rerank`), yielding 265 `(query_id, judgment_id)` pairs with paragraph references and evidence snippets.
  - All 265 rows were manually reviewed (`review_status=REVIEWED`) on the 0–2 relevance scale (179 positive, 86 non-relevant). Original `evaluation/qrels.jsonl` was preserved untouched.

---

## 4. Experimental Setup & Results (v2)

All experiments were run via `evaluation/run_experiments_v2.py` with `k_candidates=30`, `top_judgments=10`, and saved to `evaluation/results_v2/` (preserving `evaluation/results/`). Metrics below are computed over the 32 positive queries (with `Q33`–`Q35` serving as negative controls).

### Experiment A (v2): Retrieval Method Comparison

| Method | P@3 | Recall@3 | nDCG@3 | P@5 | Recall@5 | nDCG@5 | MRR | Avg Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **keyword** | 0.9062 | 0.5067 | 0.8633 | 0.7812 | 0.7130 | 0.8482 | 1.0000 | 66.50 |
| **dense** | 0.9271 | 0.5202 | 0.9062 | 0.7688 | 0.7037 | 0.8640 | 1.0000 | 44.20 |
| **hybrid** | **0.9583** | **0.5379** | **0.9503** | **0.9500** | **0.8706** | **0.9770** | **1.0000** | 89.70 |
| **hybrid_rerank** | 0.9271 | 0.5192 | 0.8693 | 0.8063 | 0.7376 | 0.8577 | 0.9844 | 776.90 |

### Experiment B (v2): Candidate Pool Depth Sensitivity (`hybrid_rerank`)

| Candidate Pool (k) | P@3 | Recall@3 | nDCG@3 | MRR | Avg Latency (ms) |
|---|---:|---:|---:|---:|---:|
| `k=10` | 0.8750 | 0.4908 | 0.8717 | 1.0000 | 259.40 |
| `k=20` | 0.9167 | 0.5140 | 0.8707 | 0.9844 | 497.00 |
| `k=30` | **0.9271** | **0.5192** | 0.8693 | 0.9844 | 748.70 |
| `k=50` | 0.8438 | 0.4746 | 0.8319 | 0.9844 | 1,175.60 |

### Original Corpus (v1) vs. Expanded Corpus (v2) Comparison

> **Methodological Note:** Original v1 results (6 judgments, 5 queries) and v2 results (69 judgments, 32 positive queries) are measured on different corpus sizes and query/qrel sets and are **not** directly equivalent.

| Method | v1 P@3 | v2 P@3 | v1 Recall@3 | v2 Recall@3 | v1 MRR | v2 MRR | v1 nDCG@3 | v2 nDCG@3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **keyword** | 0.5333 | 0.9062 | 0.7333 | 0.5067 | 0.8500 | 1.0000 | 0.7686 | 0.8633 |
| **dense** | 0.5333 | 0.9271 | 0.7667 | 0.5202 | 0.8667 | 1.0000 | 0.7249 | 0.9062 |
| **hybrid** | 0.4667 | 0.9583 | 0.6667 | 0.5379 | 0.8500 | 1.0000 | 0.7380 | 0.9503 |
| **hybrid_rerank** | 0.5333 | 0.9271 | 0.7333 | 0.5192 | 0.8400 | 0.9844 | 0.7686 | 0.8693 |

---

## 5. Robustness Tests & Performance

- **Test Suite (`tests/test_e2e_pipeline.py`):** Expanded from 46 to **54 tests** (all 54 passing in 15.89s), adding checks for expanded corpus integrity, duplicate prevention, empty/whitespace queries, 200+ word queries, no-result keyword queries, exact statutory terms, semantic paraphrases, and malformed filters.
- **Performance Report:** See [docs/performance_analysis_v2.md](file:///e:/Vidhi/VidhiLens/docs/performance_analysis_v2.md).

---

## 6. Challenges, Limitations & Future Work

1. **Pooling Bias in Candidate Qrels:** Because `qrels_candidates_v2.csv` was constructed from top-5 pooled outputs of the 4 retrieval modes, `hybrid` (RRF) naturally benefits from multi-retriever consensus. Exhaustive annotation across all 69 judgments per query would eliminate pooling bias.
2. **Cross-Encoder Domain Mismatch:** `cross-encoder/ms-marco-MiniLM-L-6-v2` is trained on web search (MS MARCO) rather than Indian legal text, which explains why `hybrid` (RRF) outperformed `hybrid_rerank` at `k=30` and `k=50` on the expanded corpus. Fine-tuning a legal cross-encoder or using a legal-domain reranker is a clear next step.
3. **Recall@3 Drop with Corpus Growth:** `Recall@3` is lower in v2 (~0.51–0.54) than v1 (~0.67–0.77) because each query now has ~5.6 relevant judgments on average in the larger 69-judgment corpus, making it mathematically impossible for top-3 results to achieve 1.0 recall.
