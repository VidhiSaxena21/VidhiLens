# VidhiLens — Stage Completion Reports

This folder contains individual completion reports for every stage of the VidhiLens project.  
**Project:** Semantic Retrieval and Argument-Aware Ranking of Indian Legal Precedents  
**Domain:** Supreme Court of India — Employment / Service Law  
**Overall Status:** ✅ 100% Complete (92/92 phases, 11 milestones tagged)

---

## Report Index

| File | Covers | Milestone | Status |
|---|---|---|---|
| [stage0_setup_foundations.md](stage0_setup_foundations.md) | Stage 0 — Setup, Docker, Next.js, FastAPI skeleton | M0 | ✅ |
| [stage1_data_acquisition.md](stage1_data_acquisition.md) | Stage 1 — Cloud data acquisition, AWS S3, provenance manifest, zero local PDF storage | M1 | ✅ |
| [stage2_extraction_cleaning.md](stage2_extraction_cleaning.md) | Stage 2 — In-memory PDF extraction, SCR artifact cleaning, paragraph segmentation, domain filtering | M2 | ✅ |
| [stage3_database_ingestion.md](stage3_database_ingestion.md) | Stage 3 — PostgreSQL schema, pgvector, GIN tsvector index, HNSW index, chunking | M3 | ✅ |
| [stage4_embeddings_semantic_search.md](stage4_embeddings_semantic_search.md) | Stage 4 — BAAI/bge-small-en-v1.5 embeddings, 117 chunks vectorised, dense search | M4 | ✅ |
| [stage5_hybrid_retrieval_reranking.md](stage5_hybrid_retrieval_reranking.md) | Stage 5 — Keyword search, RRF fusion, cross-encoder reranker, 4-mode `/retrieve` endpoint | M5 | ✅ |
| [stage6_7_evaluation_argument_aware.md](stage6_7_evaluation_argument_aware.md) | Stages 6+7 — Experiments A, B, C; IR metrics; stance classification | M6, M7 | ✅ |
| [stage8_rag_citation_verification.md](stage8_rag_citation_verification.md) | Stage 8 — RAG grounded brief synthesis, 3-tier citation verifier, 100% verification rate | M8 | ✅ |
| [stage9_10_web_app_testing_final.md](stage9_10_web_app_testing_final.md) | Stages 9+10 — Next.js web app, 46/46 E2E tests, Experiment D ablation, security audit, final report | M9, M10 | ✅ |

---

## Quick Stats

| Metric | Value |
|---|---|
| Total stages | 11 (Stage 0 through Stage 10) |
| Total phases | 92 / 92 complete |
| Git milestones | m0, m1, m2, m3, m4, m5, m6, m7, m8, m9, m10 |
| Judgments in corpus | 6 (Employment/Service Law, SC of India) |
| Judgment chunks in DB | 117 |
| Embeddings stored | 117 (BAAI/bge-small-en-v1.5, 384-dim) |
| Local PDF storage | **0 bytes** (all PDFs stream from AWS S3) |
| E2E tests | 46 / 46 passed |
| Best nDCG@3 | 0.7686 (Full Pipeline: Hybrid + Cross-Encoder Reranker) |
| Stance accuracy (Experiment C) | 100% (5/5) |
| RAG citation verification rate | 100% |

---

## Grouping Note

Stages 6 and 7 are covered in a single report because Experiment C (Stage 7 — argument-aware analysis) uses the same evaluation infrastructure (queries, qrels, metrics module) built in Stage 6.

Stages 9 and 10 are covered in a single report because Stage 10 (testing, ablation, final report) is the culmination of Stage 9's web application and all previous stages combined.

---

## Project Final Architecture

```
Advocate (Browser) → Next.js (port 3000)
                         │
                         ▼ (API proxy routes)
                   FastAPI ML Service (port 8000)
                         │
                         ▼ (psycopg3 + pgvector)
              PostgreSQL 16 + pgvector (Docker, port 5432)
                         │
                         ▼ (in-memory HTTPS streaming)
              AWS Open Data S3 — Original judgment PDFs (CC-BY-4.0)
```
