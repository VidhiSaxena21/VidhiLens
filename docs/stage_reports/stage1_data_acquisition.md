# Stage 1 Completion Report — Data Source Verification and Corpus Acquisition
## VidhiLens: Semantic Retrieval and Argument-Aware Ranking of Indian Legal Precedents

| Field | Detail |
|---|---|
| **Stage** | 1 — Data Source Verification and Corpus Acquisition |
| **Target Week** | Week 2 |
| **Milestone** | M1 |
| **Status** | ✅ Complete |
| **Phases Completed** | 8 / 8 (100%) |
| **Git Tag** | `m1` |

---

## What This Stage Did

Stage 1 verified which legal data we are legally allowed to use, designed a **hybrid cloud-based acquisition architecture** that eliminates the need to store raw PDFs locally, and built the provenance tracking manifest.

---

## Core Architectural Innovation: Zero Local PDF Storage

Traditional approach would download 3,000+ PDFs (8–15 GB) to disk. VidhiLens streams them in-memory instead:

```
AWS Open Data S3 ──→ Fetch lightweight index (<100 KB) ──→ Filter by domain
                                  │
                                  ▼
                       Stream PDF in-memory (BytesIO)
                           ├── Compute SHA-256 hash ──→ manifest.csv
                           ├── Extract text via PyMuPDF ──→ PostgreSQL
                           └── Discard buffer ──→ 0.00 MB on disk
```

**Result: Local PDF storage footprint = 0 bytes.**

---

## Phase-by-Phase Summary

### Phase 1.1 — Data-Source Verification Sheet
Created `docs/data-source-verification.md` — a formal legal audit covering:

| Source | Verdict |
|---|---|
| **AWS Open Data: Indian Supreme Court Judgments** | ✅ **Primary source** — CC-BY-4.0, public access, bulk download permitted |
| eCourts / SCI portal | ❌ Do not scrape — automated access terms unverified |
| Indian Kanoon API | ⚠️ Optional supplement only — prepaid per-request pricing |
| Third-party commercial APIs | ❌ Do not rely on — unverified marketing claims |
| India Code (legislation) | ⚠️ Read terms before use — only store statute names/numbers |

### Phase 1.2 — Verify AWS Supreme Court Dataset
Verified live endpoints, bucket layout, and licence:

| Property | Value |
|---|---|
| S3 Bucket | `s3://indian-supreme-court-judgments` |
| Public HTTPS base | `https://indian-supreme-court-judgments.s3.amazonaws.com` |
| Licence | **CC-BY-4.0** (attribution required) |
| Cost | ₹0 — AWS Open Data programme pays egress |
| Index files | `data/tar/year=YYYY/english/english.index.json` |
| PDF location | `data/pdf/year=YYYY/english/<filename>.pdf` |
| Coverage | 1950–2025, bi-monthly updates |

### Phase 1.3 — Verify Secondary Sources
All five secondary sources audited with usage verdicts. Indian Kanoon API documented as optional (₹500 test credit; research use may qualify for ₹10,000/month free tier).

### Phase 1.4 — Download and Inspect Metadata
- Fetched 4 year indices (2018, 2020, 2022, 2024) via HTTPS — no AWS account required.
- Total index download: **108 KB** (JSON files in `data/raw/metadata/`).
- Corpus pool revealed: **3,165 Supreme Court judgments** across the 4 years.

### Phase 1.5 — Select Candidate Years
| Year | Total Judgments in Index | Reason Selected |
|---|---|---|
| 2018 | ~850 | Pre-pandemic, stable bench composition |
| 2020 | ~780 | COVID-era service law disputes |
| 2022 | ~820 | Post-amendment employment cases |
| 2024 | ~715 | Most recent available |

### Phase 1.6 — Hybrid Stream Acquisition Pipeline
Implemented `pipeline/01_stream_acquire.py`:
- Fetches PDF bytes over HTTPS into `io.BytesIO` buffer.
- Passes buffer to PyMuPDF `fitz.open(stream=...)`.
- Applies domain filter (employment law keywords).
- Computes SHA-256 hash of raw bytes.
- Writes provenance row to `data/manifest.csv`.
- Discards buffer — zero disk footprint.

**Script also handles:**
- Resume on restart (skips already-processed file IDs).
- Safe retry with exponential back-off on network errors.
- Duplicate detection via SHA-256 comparison.

### Phase 1.7 — Provenance Manifest
`data/manifest.csv` schema:

| Column | Example |
|---|---|
| `file_id` | `2018/2018_11_455_469_EN.pdf` |
| `year` | `2018` |
| `source_url` | Full HTTPS S3 URL |
| `retrieved_at` | `2026-11-14T10:39:33Z` (ISO 8601) |
| `sha256` | 64-character hex hash |
| `size_bytes` | `202014` |
| `licence` | `CC-BY-4.0` |
| `attribution` | Full attribution text |
| `status` | `verified` |
| `is_duplicate` | `no` |

**6 judgments verified in manifest, 0 duplicates detected.**

### Phase 1.8 — Storage Audit and Milestone M1
| Location | Storage Used |
|---|---|
| `data/raw/pdfs/` | **0 bytes** |
| `data/raw/metadata/` (JSON indices) | **108 KB** |
| `data/manifest.csv` | **3.5 KB** |
| Total local overhead | **< 150 KB** |

---

## Key Files Created

| File | Purpose |
|---|---|
| `docs/data-source-verification.md` | Legal audit of all data sources |
| `pipeline/01_download_metadata.py` | Fetches year index JSON files |
| `pipeline/01_stream_acquire.py` | In-memory streaming acquisition |
| `data/manifest.csv` | SHA-256 provenance manifest (6 judgments) |

---

## Milestone M1 Checklist

- [x] Data-source verification sheet complete with verdicts and dates.
- [x] CC-BY-4.0 attribution text prepared for the app and report.
- [x] Year indices fetched (`data/raw/metadata/index_*.json`).
- [x] Stream acquisition pipeline tested and verified.
- [x] Provenance manifest generated with SHA-256, source URL, licence.
- [x] Zero permanent PDF disk footprint maintained.
- [x] `m1` git tag created.
