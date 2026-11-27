# Stage 5 Completion Report — Keyword, Hybrid Retrieval and Reranking
## VidhiLens: Semantic Retrieval and Argument-Aware Ranking of Indian Legal Precedents

| Field | Detail |
|---|---|
| **Stage** | 5 — Keyword, Hybrid Retrieval and Reranking |
| **Target Week** | Week 5 |
| **Milestone** | M5 |
| **Status** | ✅ Complete |
| **Phases Completed** | 7 / 7 (100%) |
| **Git Tag** | `m5` |

---

## What This Stage Did

Stage 5 built the full hybrid retrieval pipeline: PostgreSQL full-text keyword search, Reciprocal Rank Fusion (RRF) to merge results, judgment-level aggregation, and a cross-encoder reranker — all behind a single `/retrieve` endpoint with four switchable modes.

---

## Why Hybrid Retrieval for Legal Search?

| Method | Good at | Fails at |
|---|---|---|
| **Keyword** | Exact terms (`Section 25F`, `Article 311(2)`, case names) | Synonyms, paraphrase, different wording |
| **Dense semantic** | Paraphrase (`"dismissed without hearing"` = `"audi alteram partem"`) | Exact identifiers, rare legal terms |
| **Hybrid (RRF)** | Both — each fills the other's gaps | Needs a fusion rule |
| **Hybrid + reranker** | Fine-grained ordering at top of results | Reranker cannot recover missed candidates |

---

## Phase-by-Phase Summary

### Phase 5.1 — Keyword Search (PostgreSQL FTS)
`apps/ml-service/app/retrieval/keyword.py`:

```sql
SELECT c.id, c.judgment_id,
       ts_rank(c.tsv, query) AS score,
       c.text, c.para_start, c.para_end
FROM judgment_chunks c,
     websearch_to_tsquery('english', %(q)s) query
WHERE c.tsv @@ query
ORDER BY score DESC
LIMIT %(k)s;
```

- Uses PostgreSQL's `tsvector`/`tsquery` with English stemming.
- `websearch_to_tsquery` accepts natural language (AND by default).
- Returns same schema as `dense_search` — enables drop-in fusion.

### Phase 5.2 — Long Query Handling
For natural language queries, `websearch_to_tsquery` with AND is too strict (no chunk contains all words). Solution: extract key legal terms and join with OR:

```python
legal_stopwords = {"the", "a", "of", "in", "and", "is", "was", "that", "for", "to"}
key_terms = [w for w in query.lower().split() if w not in legal_stopwords]
tsquery = " | ".join(key_terms)  # OR query
```

This ensures `"Section 25F retrenchment"` finds chunks with either "25F" or "retrenchment", not requiring both.

### Phase 5.3 — Reciprocal Rank Fusion (RRF)
`apps/ml-service/app/retrieval/fusion.py`:

```python
def rrf(result_lists: list[list[dict]], k: int = 60, top_n: int = 50):
    """
    RRF score = Σ 1/(k + rank_in_list)  for each list the chunk appears in.
    k=60 is standard; prevents rank-1 from dominating too heavily.
    """
    scores, items = {}, {}
    for results in result_lists:
        for rank, item in enumerate(results, start=1):
            cid = item["chunk_id"]
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
            items.setdefault(cid, item)
    ranked = sorted(scores, key=scores.get, reverse=True)[:top_n]
    return [{**items[c], "fused_score": scores[c]} for c in ranked]
```

**Why RRF instead of score averaging?**
Keyword `ts_rank` scores and cosine similarity scores are on different scales — they cannot be directly averaged. RRF uses only *ranks*, which are scale-invariant.

**Worked example:**
- Chunk X: rank 1 in keyword, rank 3 in dense → `1/61 + 1/63 = 0.03226`
- Chunk Y: rank 1 in dense only → `1/61 = 0.01639`
- Chunk X wins because **both** methods agree it is relevant.

### Phase 5.4 — Judgment-Level Aggregation
Retrieval returns chunks; advocates need judgments. `aggregate_to_judgments()`:

```
judgment_score = max(chunk_score) + 0.1 × sum(next two best chunk scores)
```

- Best chunk dominates (a judgment with one highly relevant paragraph wins over one with many mediocre ones).
- Bonus term rewards depth of coverage (multiple strong paragraphs = richer authority).
- Returns top 1–3 evidence chunks per judgment.

### Phase 5.5 — Cross-Encoder Reranker
`apps/ml-service/app/retrieval/rerank.py`:
- Model: `cross-encoder/ms-marco-MiniLM-L-6-v2` (22M parameters, fast on CPU).
- Loaded **once at startup**, not per request.
- Reranks top 30 fused chunks: reads query + passage jointly through full transformer attention.
- Result: more accurate relevance ordering than bi-encoder alone.

**Why use a cross-encoder only after first-stage retrieval?**
A cross-encoder must run for every (query, passage) pair at query time — O(n) in corpus size. For 117 chunks this is fast, but at millions of chunks it would be prohibitively slow. The pattern is: bi-encoder retrieves 30 candidates cheaply → cross-encoder reranks just those 30.

### Phase 5.6 — Four-Mode Orchestrator
`apps/ml-service/app/retrieval/orchestrator.py`:

| Mode | Pipeline |
|---|---|
| `keyword` | PostgreSQL FTS only |
| `dense` | HNSW vector search only |
| `hybrid` | keyword + dense, fused via RRF |
| `hybrid_rerank` | keyword + dense + RRF + cross-encoder reranker |

One `/retrieve` endpoint, mode selectable per request — enables the same code to run in experiments and in the live UI.

### Phase 5.7 — Config File and Latency Measurement

`apps/ml-service/retrieval_config.yaml`:
```yaml
k_candidates: 30
rrf_k: 60
rerank_top_n: 30
aggregation_bonus: 0.1
hnsw_ef_search: 100
embedding_model_id: 1
reranker_name: cross-encoder/ms-marco-MiniLM-L-6-v2
```

**Latency measurements (4 queries, median):**

| Mode | Avg Latency |
|---|---|
| keyword | ~71 ms |
| dense | ~553 ms (includes model warm-up) |
| hybrid | ~78 ms |
| hybrid_rerank | ~10,427 ms (first query, cold model) / ~811 ms (warm) |

---

## Key Files Created

| File | Purpose |
|---|---|
| `apps/ml-service/app/retrieval/keyword.py` | PostgreSQL FTS with OR-expanded query |
| `apps/ml-service/app/retrieval/fusion.py` | Reciprocal Rank Fusion (RRF) |
| `apps/ml-service/app/retrieval/rerank.py` | Cross-encoder reranker |
| `apps/ml-service/app/retrieval/orchestrator.py` | 4-mode retrieval + judgment aggregation + stance |
| `apps/ml-service/retrieval_config.yaml` | All tunable parameters in one file |
| `evaluation/results/latency.csv` | Measured latency per mode per query |

---

## Milestone M5 Checklist

- [x] Keyword, dense, hybrid, and hybrid+rerank modes all return results.
- [x] RRF correctly elevates chunks appearing in both result lists.
- [x] Judgment-level aggregation with top-3 evidence chunks per judgment.
- [x] Cross-encoder reranker changes top-result ordering (verified manually).
- [x] All tunable parameters in `retrieval_config.yaml`.
- [x] Latency table saved in `evaluation/results/latency.csv`.
- [x] `m5` git tag created.
