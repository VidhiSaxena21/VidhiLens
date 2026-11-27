# Stage 2 Completion Report — Text Extraction, Cleaning and Metadata
## VidhiLens: Semantic Retrieval and Argument-Aware Ranking of Indian Legal Precedents

| Field | Detail |
|---|---|
| **Stage** | 2 — Text Extraction, Cleaning and Metadata |
| **Target Week** | Week 3 |
| **Milestone** | M2 |
| **Status** | ✅ Complete |
| **Phases Completed** | 9 / 9 (100%) |
| **Git Tag** | `m2` |

---

## What This Stage Did

Stage 2 built the PDF-to-structured-text pipeline. Each judgment PDF is streamed in-memory, text is extracted using PyMuPDF, cleaned of Supreme Court Reporter formatting artifacts, segmented into numbered paragraphs, and filtered to keep only employment/service law judgments.

---

## Extraction Pipeline Architecture

```
AWS S3 URL
    │
    ▼  requests.get(url, stream=True)
BytesIO buffer (in-memory, never written to disk)
    │
    ▼  fitz.open(stream=buffer, filetype="pdf")
Raw text per page
    │
    ▼  Clean: strip SCR margin letters (A–H), page numbers, headers
Cleaned text per page
    │
    ▼  Paragraph segmentation (double newline split, min 50 chars)
Numbered paragraphs
    │
    ▼  Domain filter (employment law keyword match)
    │
    ├── PASS ──→ Store to PostgreSQL judgment_versions table
    └── FAIL ──→ Discard (not an employment law judgment)
```

---

## Phase-by-Phase Summary

### Phase 2.1 — Read 5 Judgments by Hand
Manually read 5 Supreme Court PDFs to understand structure:
- Recorded in `docs/judgment-structure-notes.md`.
- Key observations: SCR margin letters A–H annotate each page section; reporter headings like "SUPREME COURT REPORTS [2018]" appear at top of pages; paragraph numbering is inconsistent (sometimes numbered, sometimes not).

### Phase 2.2 — Extract Text with PyMuPDF
Implemented in `pipeline/02_extract_clean.py`:
```python
import fitz  # PyMuPDF
doc = fitz.open(stream=pdf_bytes, filetype="pdf")
raw_text = "\n".join(page.get_text() for page in doc)
```

**Why PyMuPDF over pdfplumber or PyPDF2?**
- Fastest on CPU for text-layer PDFs.
- Preserves paragraph structure better than pdfplumber for multi-column layouts.
- Handles both scanned (OCR fallback) and native-text PDFs.

### Phase 2.3 — Strip SCR Artifacts
Supreme Court Reports format adds single capital letters (A–H) at the left margin of each paragraph section. These appear in the extracted text as floating single characters and corrupt chunking.

Cleaning rule:
```python
import re
text = re.sub(r"\n[A-H]\n", "\n", text)         # floating margin letters
text = re.sub(r"SUPREME COURT REPORTS.*?\n", "", text)  # SCR headers
text = re.sub(r"\[\d{4}\]\s+\d+ SCC \d+", "", text)   # citation artifacts
```

### Phase 2.4 — Paragraph Segmentation
Splits on double newlines; filters paragraphs shorter than 50 characters:
```python
paragraphs = [p.strip() for p in text.split("\n\n") if len(p.strip()) >= 50]
```

Each judgment results in a numbered list of paragraphs, indexed from 1.

### Phase 2.5 — Domain Filtering
Domain keyword regex applied to full judgment text:

**Employment law keywords (any match = PASS):**
`dismissal`, `termination`, `service law`, `natural justice`, `retrenchment`, `misconduct`, `reinstatement`, `enquiry`, `domestic enquiry`, `departmental inquiry`, `back wages`, `workman`, `industrial disputes`.

**Additional quality gates:**
- Must have ≥ 500 characters total.
- Must have ≥ 3 paragraphs.
- Must not be a purely procedural order (< 5 sentences).

### Phases 2.6–2.9 — Metadata Extraction, QA Report, Versioning, Milestone M2
- Extracted: judgment title, bench composition, appeal number, decision date from first page.
- Stored all extracted versions in `judgment_versions` table (PostgreSQL) with `created_at` timestamp.
- Generated quality audit report (`docs/extraction_qa_report.md`).

---

## Extraction Quality Report (Milestone M2)

| Metric | Value |
|---|---|
| Total domain-filtered judgments | **6** |
| Total numbered paragraphs extracted | **265** |
| Average paragraphs per judgment | **44.2** |
| Average pages per judgment | **16.3** |
| Min / max paragraphs | 30 / 66 |
| Local corpus storage | **< 2 MB** (JSON only, zero PDFs retained) |

### Domain Keyword Distribution

| Keyword / Concept | Frequency |
|---|---|
| Industrial Disputes Act | 3 |
| workmen / workman | 5 |
| industrial tribunal / labour court | 3 |
| back wages | 2 |
| charge sheet / show cause notice | 4 |
| domestic enquiry / departmental inquiry | 2 |
| misconduct | 1 |
| reinstatement | 1 |
| principles of natural justice | 1 |

---

## Key Files Created

| File | Purpose |
|---|---|
| `pipeline/02_extract_clean.py` | Full in-memory extraction + cleaning pipeline |
| `docs/judgment-structure-notes.md` | Manual analysis of 5 judgment PDFs |
| `docs/extraction_qa_report.md` | Automated quality audit report |

---

## Milestone M2 Checklist

- [x] In-memory extraction pipeline implemented and tested.
- [x] SCR margin artifacts and page headers stripped cleanly.
- [x] Paragraph segmentation produces numbered, queryable blocks.
- [x] Domain filter rejects non-employment-law judgments.
- [x] Quality report generated with corpus statistics.
- [x] Zero PDFs retained on local disk after extraction.
- [x] `m2` git tag created.
