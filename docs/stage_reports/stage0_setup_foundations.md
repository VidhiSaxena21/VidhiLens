# Stage 0 Completion Report — Setup and Foundations
## VidhiLens: Semantic Retrieval and Argument-Aware Ranking of Indian Legal Precedents

| Field | Detail |
|---|---|
| **Stage** | 0 — Setup and Foundations |
| **Target Week** | Week 1 |
| **Milestone** | M0 |
| **Status** | ✅ Complete |
| **Phases Completed** | 8 / 8 (100%) |
| **Git Tag** | `m0` |

---

## What This Stage Did

Stage 0 established the entire development environment: repository skeleton, toolchain, database, Python ML service, and a Next.js frontend. No legal logic was built yet — the goal was to prove all three services can start, talk to each other, and pass a health check.

---

## Phase-by-Phase Summary

### Phase 0.1 — Freeze Scope and Decision Log
- Defined project scope: Supreme Court of India, Employment/Service Law domain only.
- Created `docs/decisions.md` logging all 9 architectural decisions:

| Decision | Chosen Value |
|---|---|
| D1 | Supreme Court of India only |
| D2 | Employment / service law (dismissal, misconduct, domestic enquiry, natural justice) |
| D3 | ~300–600 judgments corpus size |
| D4 | AWS Open Data S3 — primary data source (CC-BY-4.0) |
| D5 | 1-student project |
| D6 | Ordinary laptop, no GPU required |
| D7 | Retrieval code lives in Python ml-service (not Node.js) |
| D8 | Pluggable LLM provider (free-tier API or Ollama) |
| D9 | Authentication deferred to Stage 9 |

### Phase 0.2 — Install Toolchain
All tools verified and working:

| Tool | Version Checked |
|---|---|
| Node.js / npm | ✅ |
| Python 3.13 | ✅ |
| Docker Desktop | ✅ (version 29.9.3) |
| Git | ✅ |
| AWS CLI (anonymous access) | ✅ |

Recorded in `docs/setup_notes.md`.

### Phase 0.3 — GitHub Repository and Folder Skeleton
Created monorepo structure:

```
VidhiLens/
├── apps/
│   ├── api/          (placeholder — later replaced by Next.js API routes)
│   ├── ml-service/   (Python FastAPI)
│   └── web/          (Next.js frontend)
├── pipeline/         (data processing scripts)
├── evaluation/       (experiment scripts and results)
├── db/migrations/    (SQL schema files)
├── docs/             (reports, decisions, notes)
├── data/             (manifest.csv, metadata)
├── tests/            (E2E test suite)
└── notebooks/
```

### Phase 0.4 — PostgreSQL + pgvector via Docker
- Docker Compose file created (`docker-compose.yml`).
- Image: `pgvector/pgvector:pg16`.
- Container name: `vidhilens_db`, port `5432`.
- Database: `vidhilens`, user: `vidhi`.
- pgvector extension enabled and verified: `SELECT '[1,2,3]'::vector;` → `[1,2,3]` ✅
- Named volume `pgdata` ensures data persists across container restarts.

### Phase 0.5 — Python ML Service Skeleton
- Virtual environment created at `apps/ml-service/.venv` (Python 3.13).
- `requirements.txt` populated: `fastapi`, `uvicorn`, `psycopg[binary]`, `pgvector`, `numpy`, `pandas`, `pydantic`, `python-dotenv`.
- `app/main.py` created with `/health` endpoint.
- Verified: `GET http://localhost:8000/health` → `{"status":"ok","service":"ml-service"}` ✅

### Phase 0.6 — Express Backend (Later Replaced)
Originally created an Express backend. By Stage 9, all backend logic was migrated into **Next.js API routes** (`apps/web/app/api/`) to simplify the stack from 3 services to 2. The original Express API directory is kept as a placeholder.

### Phase 0.7 — Next.js Frontend
- Created `apps/web` using Next.js 16, TypeScript, Tailwind CSS v4, App Router.
- Tailwind v4 compatibility fix applied: `@tailwindcss/postcss` package, `@import "tailwindcss"` directive.
- Home page fetches `/api/health` and displays three status dots: API ● DB ● ML.

### Phase 0.8 — One-Command Startup and README
- `docker-compose.yml` for DB start.
- `README.md` written with prerequisites, setup commands, port map.
- Git tag `m0` created.

---

## Key Files Created

| File | Purpose |
|---|---|
| `docker-compose.yml` | Starts PostgreSQL + pgvector container |
| `apps/ml-service/app/main.py` | FastAPI with /health |
| `apps/web/app/page.tsx` | Frontend health dashboard |
| `docs/decisions.md` | 9 architectural decisions |
| `docs/setup_notes.md` | Toolchain version log |
| `.gitignore` | Excludes .env, venvs, PDFs, build outputs |
| `.env.example` | Template for environment variables |

---

## Milestone M0 Checklist

- [x] PostgreSQL + pgvector container running and healthy on port 5432.
- [x] FastAPI ML service responding at `localhost:8000/health`.
- [x] Next.js web app running at `localhost:3000`.
- [x] All three services connected (health check chain passes).
- [x] `docs/decisions.md` exists with all 9 decisions.
- [x] `m0` git tag created.
- [x] README tested from scratch.

---

## Common Errors Encountered and Fixed

| Error | Fix |
|---|---|
| PowerShell `&&` syntax error | Used `;` separator instead |
| Tailwind v4 PostCSS incompatibility | Installed `@tailwindcss/postcss`, updated `postcss.config.mjs` |
| Zod v4 URL validation syntax change | Used `z.string().min(1)` instead of `.url()` |
| Python 3.13 PyTorch wheel not on PyPI | Installed CPU wheels from `download.pytorch.org/whl/cpu` |
| HuggingFace symlinks warning on Windows | Allowed gracefully; used default cache directory |
