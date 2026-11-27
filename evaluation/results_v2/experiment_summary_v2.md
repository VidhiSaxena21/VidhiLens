# VidhiLens — Phase 6: Expanded Corpus Evaluation Report (v2)

**Evaluation Status:** Human-Reviewed (`qrels_v2.jsonl`, 265 reviewed pairs across 35 queries)  
**Corpus Size:** 69 unique judgments, 2,307 chunks  

## 1. Experiment A (v2): Retrieval Method Comparison (32 Positive Queries)

| Method | P@3 | Recall@3 | nDCG@3 | P@5 | Recall@5 | nDCG@5 | MRR | Avg Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **keyword** | 0.9062 | 0.5067 | 0.8633 | 0.7812 | 0.7183 | 0.8482 | 1.0000 | 66.54 |
| **dense** | 0.9271 | 0.5202 | 0.9062 | 0.7688 | 0.7043 | 0.8640 | 1.0000 | 44.17 |
| **hybrid** | 0.9583 | 0.5379 | 0.9503 | 0.9500 | 0.8704 | 0.9770 | 1.0000 | 89.70 |
| **hybrid_rerank** | 0.9271 | 0.5192 | 0.8693 | 0.8063 | 0.7433 | 0.8577 | 0.9844 | 776.88 |

## 2. Experiment B (v2): Candidate Pool Depth Sensitivity (`hybrid_rerank`)

| Candidate Pool (k) | P@3 | Recall@3 | nDCG@3 | MRR | Avg Latency (ms) |
|---|---:|---:|---:|---:|---:|
| k=10 | 0.8750 | 0.4908 | 0.8717 | 1.0000 | 259.44 |
| k=20 | 0.9167 | 0.5140 | 0.8707 | 0.9844 | 496.99 |
| k=30 | 0.9271 | 0.5192 | 0.8693 | 0.9844 | 748.68 |
| k=50 | 0.8438 | 0.4746 | 0.8319 | 0.9844 | 1175.56 |

## 3. Original Corpus vs. Expanded Corpus Comparison

> **Note:** Original results (6 judgments, 5 queries) and Expanded results (69 judgments, 32 positive queries + 3 negative controls) are measured on different corpus sizes and query sets, so they are **not** directly equivalent.

| Method | Orig P@3 | Exp P@3 | Orig R@3 | Exp R@3 | Orig MRR | Exp MRR | Orig nDCG@3 | Exp nDCG@3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **keyword** | 0.5333 | 0.9062 | 0.7333 | 0.5067 | 0.85 | 1.0000 | 0.7686 | 0.8633 |
| **dense** | 0.5333 | 0.9271 | 0.7667 | 0.5202 | 0.8667 | 1.0000 | 0.7249 | 0.9062 |
| **hybrid** | 0.4667 | 0.9583 | 0.6667 | 0.5379 | 0.85 | 1.0000 | 0.738 | 0.9503 |
| **hybrid_rerank** | 0.5333 | 0.9271 | 0.7333 | 0.5192 | 0.84 | 0.9844 | 0.7686 | 0.8693 |
