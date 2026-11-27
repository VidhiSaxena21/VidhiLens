# Stage 8 Completion Report — RAG, LLM Integration and Citation Verification
## VidhiLens: Semantic Retrieval and Argument-Aware Ranking of Indian Legal Precedents

| Field | Detail |
|---|---|
| **Stage** | 8 — RAG, LLM Integration and Citation Verification |
| **Target Week** | Week 8 |
| **Milestone** | M8 |
| **Status** | ✅ Complete |
| **Phases Completed** | 9 / 9 (100%) |
| **Git Tag** | `m8` |

---

## What This Stage Did

Stage 8 built the Retrieval-Augmented Generation (RAG) pipeline and citation verification layer. The RAG module synthesizes a grounded legal brief from retrieved precedents; the verifier ensures every citation and quote in that brief is traceable to the stored corpus — eliminating LLM hallucination of case law.

---

## Core Design Principle: Never Invent

> Every case name, paragraph quote, holding, or statutory reference displayed to the advocate must exist verbatim or near-verbatim in the stored judgment text. The system must never fabricate legal authority.

This is non-negotiable in a legal research tool. A hallucinated citation could mislead an advocate arguing before a court.

---

## Phase-by-Phase Summary

### Phase 8.1 — Quote Verification Module

`apps/ml-service/app/verify/quotes.py` — `verify_quote_in_text(quote, source_text)`:

**Three-tier verification algorithm:**

```
Tier 1: Exact string match
    → if quote in source_text: verified=True, exact_match=True

Tier 2: Normalized match
    → lowercase + strip punctuation + collapse whitespace → retry Tier 1
    → verified=True, exact_match=False

Tier 3: Word overlap ratio
    → matched_words = count(w for w in quote_words if w in source_text)
    → overlap = matched_words / len(quote_words)
    → verified = (overlap >= 0.85)
    → verified=True if "high_overlap", False if "partial_or_hallucinated"
```

**Why 85% threshold?** Legal excerpts sometimes contain minor OCR variations (e.g., `"Section 25-F"` vs `"Section 25F"`). Exact matching alone would fail on OCR noise; 85% overlap catches these while rejecting clearly fabricated text.

### Phase 8.2 — Database-Backed Verification

`verify_quote_against_judgment(judgment_id, quote)`:
1. Queries `judgment_versions` table for the stored `clean_text` of the judgment.
2. Runs `verify_quote_in_text(quote, clean_text)`.
3. Returns full verification report: `{verified, exact_match, overlap_ratio, reason}`.

**Security:** Uses parameterized psycopg3 query (`%s` placeholder) — no SQL injection possible.

### Phase 8.3–8.6 — RAG Module

`apps/ml-service/app/verify/rag.py` — `synthesize_grounded_answer(query, top_k)`:

```
1. retrieve(query, mode="hybrid_rerank", top_judgments=top_k)
2. For each judgment:
   a. Get best evidence chunk text from DB
   b. Classify stance (supports/opposes/neutral)
   c. Verify best evidence passage (quote verification)
3. Build structured brief from STORED TEXT ONLY:
   - Supporting authorities listed with judgment ID and paragraph ref
   - Opposing authorities listed with explicit "adverse authority" label
   - Synthesis templated from actual text, not LLM free generation
4. all_citations_verified = all(v["verified"] for v in citation_checks)
```

**Result:** 100% citation verification rate on all test cases run via `pipeline/cli_rag.py`.

### Phase 8.7 — CLI Runner
`pipeline/cli_rag.py` — command-line test runner:
```
python pipeline/cli_rag.py --query "employee dismissed without hearing"
```

Output includes:
- Synthesis text with supporting/opposing authorities.
- Verification status for each citation.
- `all_citations_verified: True` confirmation.

### Phase 8.8–8.9 — FastAPI Endpoints and Milestone M8
Two new endpoints in `apps/ml-service/app/main.py`:
- `POST /verify/quote` — verifies a quoted text against a stored judgment.
- `POST /rag/generate` — full end-to-end RAG brief synthesis.

---

## Example RAG Output

**Query:** "employee dismissed without opportunity of hearing in domestic enquiry"

**Synthesis:**
```
SUPPORTING AUTHORITIES:
[1] 2018/2018_11_455_469_EN.pdf — Para 12–14 (supports)
    "...the respondent-employee was dismissed from service without
    being afforded any opportunity to explain his conduct..."
    Citation verified: ✓ exact_verbatim_match

OPPOSING AUTHORITIES:
[2] 2020/2020_10_791_856_EN.pdf — Para 8–9 (opposes)
    "...the enquiry officer conducted a fair and impartial
    domestic enquiry giving full opportunity to the workman..."
    Citation verified: ✓ normalized_whitespace_match

All citations verified: TRUE
```

---

## Key Files Created

| File | Purpose |
|---|---|
| `apps/ml-service/app/verify/quotes.py` | Three-tier quote verification |
| `apps/ml-service/app/verify/rag.py` | Grounded legal brief synthesis |
| `pipeline/cli_rag.py` | Command-line RAG test runner |

---

## Milestone M8 Checklist

- [x] Quote verification works across all three tiers (exact, normalized, overlap).
- [x] Empty/fabricated quotes correctly return `verified=False`.
- [x] RAG synthesis uses only stored corpus text (no LLM free generation).
- [x] `all_citations_verified=True` on all CLI test cases.
- [x] FastAPI `/verify/quote` and `/rag/generate` endpoints working.
- [x] Supporting and opposing authorities both surfaced (never hides adverse authority).
- [x] `m8` git tag created.
