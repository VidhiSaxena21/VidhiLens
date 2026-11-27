# VidhiLens — Phase 1: Project & Corpus Audit Report

**Audit Date:** 2026-11-27  
**Repository:** `e:\Vidhi\VidhiLens`  
**Database:** PostgreSQL 16 + pgvector (`vidhilens_db` container, healthy on port 5432)

---

## 1. Executive Summary

The existing VidhiLens codebase, database, and test suite are operational and consistent with prior project records:
- **6 unique judgments** are stored in PostgreSQL (`judgments` and `judgment_versions` tables).
- **117 chunks** exist in `judgment_chunks`, and **117 embeddings** (384-dim, `BAAI/bge-small-en-v1.5`) exist in `chunk_embeddings` (100% coverage, 0 orphans, 0 duplicate chunk texts).
- **46/46 baseline E2E tests** in `tests/test_e2e_pipeline.py` pass against the live database.
- **5 evaluation queries** (`evaluation/queries.jsonl`) and **11 qrels** (`evaluation/qrels.jsonl`) exist, along with baseline experiment results in `evaluation/results/`.

---

## 2. Current Database & Corpus State

| Metric | Count / Value | Notes |
|---|---|---|
| Unique Judgments (`judgments`) | 6 | 1 from 2018, 2 from 2020, 3 from 2024 |
| Judgment Versions (`judgment_versions`) | 6 | 1:1 with judgments; `extractor='pymupdf_stream'` |
| Chunks (`judgment_chunks`) | 117 | Paragraph-aligned (target 350 words, max 600, overlap 1) |
| Embedded Chunks (`chunk_embeddings`) | 117 | 100% of chunks embedded; 0 missing |
| Embedding Models (`embedding_models`) | 1 | `BAAI/bge-small-en-v1.5` (384-dim) |
| Orphan Chunks | 0 | All chunks link to valid `judgments.id` |
| Duplicate Chunk Texts | 0 | No identical `chunk_text` rows |
| Manifest Entries (`data/manifest.csv`) | 12 | 3 each for 2018, 2020, 2022, 2024; all `CC-BY-4.0` |
| Corpus JSONs (`data/interim/corpus/`) | 6 | Matches the 6 DB judgments |

### Existing Judgments in Database

| Judgment ID | Year | Chunks | Pages / Paras | Bench | Appeal No. |
|---|---|---:|---|---|---|
| `2018/2018_11_455_469_EN.pdf` | 2018 | 17 | 15 pages, 66 paras | ABHAY MANOHAR SAPRE AND S. ABDUL NAZEER, JJ. | `(Civil Appeal No.1841 of 2010)` |
| `2020/2020_11_948_965_EN.pdf` | 2020 | 24 | 18 pages, 37 paras | INDIRA BANERJEE AND S. RAVINDRA BHAT, JJ. | `(Civil Appeal No(s)` |
| `2020/2020_13_129_150_EN.pdf` | 2020 | 30 | 22 pages, 48 paras | SANJAY KISHAN KAUL AND HRISHIKESH ROY, JJ. | `(Civil Appeal No. 9037 of 2019)` |
| `2024/2024_10_62_78_EN.pdf` | 2024 | 19 | 17 pages, 30 paras | Pamidighantam Sri Narasimha* and Pankaj Mithal, JJ. | `(Criminal Appeal No. 4003 of 2024)` |
| `2024/2024_3_627_636_EN.pdf` | 2024 | 12 | 10 pages, 44 paras | Pamidighantam Sri Narasimha* and Sandeep Mehta, JJ. | `(Civil Appeal No. 4092-4093 of 2024)` |
| `2024/2024_5_596_611_EN.pdf` | 2024 | 15 | 16 pages, 40 paras | Sanjay Karol* and Prasanna Bhalachandra Varale, JJ. | `(Civil Appeal No. 6511 of 2024)` |

### Legal Subtopics Represented
Based on `matched_keywords` in `data/interim/corpus/*.json`:
- Industrial Disputes Act / Workman / Industrial Tribunal / Labour Court / Domestic Enquiry (`2018_11_455_469`, `2024_3_627_636`, `2024_5_596_611`)
- Back wages & Standing Orders (`2024_3_627_636`, `2024_5_596_611`)
- Seniority list & Promotion (`2020_11_948_965`, `2024_10_62_78`)
- Show-cause notice & Principles of natural justice (`2020_13_129_150`)
- Charge-sheet (`2024_10_62_78`)

---

## 3. Pipeline & Architecture Audit

1. **Acquisition (`pipeline/01_stream_acquire.py`):**
   - Streams PDFs in-memory from `https://indian-supreme-court-judgments.s3.amazonaws.com/data/pdf/year=YYYY/english/<filename>`.
   - Computes SHA-256 and byte size without saving PDFs to disk.
   - Local index files exist in `data/raw/metadata/` for `2018`, `2020`, `2022`, `2024`.
2. **Extraction & Domain Filtering (`pipeline/02_extract_clean.py`):**
   - Uses PyMuPDF (`pymupdf.open(stream=resp.content, filetype="pdf")`) in memory.
   - Cleans S.C.R. margin letters (`A`–`H`) and running headers (`SUPREME COURT REPORTS`, `S.C.R.`).
   - Segments numbered paragraphs (`1.`, `2.`, `[1]`, `(1)`) with double-newline fallback.
   - Domain filter (`is_employment_domain`): requires ≥2 keyword matches from `EMPLOYMENT_KEYWORDS` or 1 unambiguous term (`industrial disputes act`, `workman`, `article 311`, `domestic enquiry`, `central administrative tribunal`).
   - **Audit Finding:** `cat` (`\bcat\b`) and `promotion` / `suspension` can occasionally match non-employment cases if paired weakly, and `2024_10_62_78_EN.pdf` is a Criminal Appeal (`Criminal Appeal No. 4003 of 2024`) that matched `promotion` + `charge-sheet`. Tightening or verifying domain relevance during expansion will improve corpus quality.
   - **Audit Finding:** `extract_metadata_from_text()` fell back to `file_id` for `title` on all 6 judgments because `versus`/`v.` often appears beyond line 15 or on the same line as party names.
3. **Chunking & Ingestion (`pipeline/chunking.py`, `pipeline/05_ingest.py`):**
   - `chunking.py` groups paragraphs up to `target_words=350`, `max_words=600`, `para_overlap=1`.
   - `05_ingest.py` is **not fully idempotent** for `judgment_versions` and `judgment_statutes` (re-ingesting an existing `judgment_id` would insert duplicate rows in those two tables). For Phase 3B, we must skip already-ingested `judgment_id`s so existing 6 records are preserved untouched.
4. **Embeddings (`pipeline/07_embed.py`):**
   - Fully idempotent: queries `LEFT JOIN chunk_embeddings e ON c.id = e.chunk_id AND e.model_id = %s WHERE e.id IS NULL`.
   - Uses `BAAI/bge-small-en-v1.5` (384-dim, normalized).
5. **Retrieval, Stance & Verification (`apps/ml-service/app/`):**
   - `keyword.py` (PostgreSQL FTS `tsv` GIN index), `dense.py` (pgvector HNSW `vector_cosine_ops`), `fusion.py` (RRF `k=60`), `rerank.py` (`cross-encoder/ms-marco-MiniLM-L-6-v2`).
   - `orchestrator.py` aggregates chunks to judgments (`best_score + 0.1 * sum(next_2_scores)`) and runs stance classification (`supports`, `opposes`, `neutral`).
   - `retrieval_config.yaml` sets `k_candidates=30`, `top_judgments=10`, `evidence_per_judgment=3`.
6. **Evaluation (`evaluation/`):**
   - `queries.jsonl`: 5 queries (`Q1`–`Q5`).
   - `qrels.jsonl`: 11 graded relevance judgments (`grade` 1 or 2).
   - `results/`: contains `experiment_a_methods.csv`, `experiment_b_candidate_depth.csv`, `experiment_c_argument.csv`, `ablation_study.csv`, `latency.csv`, `experiment_summary.md`, `ablation_summary.md`.
   - All original evaluation files must remain untouched.

---

## 4. Readiness Assessment for Phase 2–3B

- **Can the existing pipeline safely ingest more judgments?** Yes. The PostgreSQL schema (`judgments`, `judgment_versions`, `source_provenance`, `judgment_statutes`, `judgment_chunks`, `chunk_embeddings`) supports thousands of judgments without schema changes.
- **Required modifications for safe expansion:**
  1. Create a separate expansion script (`pipeline/02_expand_corpus.py`) that writes to `data/manifest_v2.csv` and skips existing `file_id`s and SHA-256 hashes.
  2. Fetch S3 index files for additional years (e.g., `2019`, `2021`, `2023`) alongside `2018`, `2020`, `2022`, `2024` for temporal diversity.
  3. Create an incremental ingestion script (or flag) that skips `judgment_id`s already in `judgments` so existing records are not duplicated.
