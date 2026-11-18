# VidhiLens Stage 6: Retrieval Evaluation Benchmark Report

## Experiment A: Method Comparison (Top-3 Benchmark)

| Method | Precision@3 | Recall@3 | MRR | nDCG@3 |
|---|:---:|:---:|:---:|:---:|
| **keyword** | 0.5333 | 0.7333 | 0.8500 | 0.7686 |
| **dense** | 0.5333 | 0.7667 | 0.8667 | 0.7249 |
| **hybrid** | 0.4667 | 0.6667 | 0.8500 | 0.7380 |
| **hybrid_rerank** | 0.5333 | 0.7333 | 0.8400 | 0.7686 |

## Experiment B: Candidate Depth Sensitivity (Hybrid + Reranker)

| Candidate Pool (k) | Precision@3 | Recall@3 | MRR | nDCG@3 |
|---|:---:|:---:|:---:|:---:|
| k=10 | 0.4000 | 0.5667 | 0.8400 | 0.7105 |
| k=20 | 0.4000 | 0.5667 | 0.8400 | 0.7105 |
| k=30 | 0.5333 | 0.7333 | 0.8400 | 0.7686 |
| k=50 | 0.5333 | 0.7333 | 0.8400 | 0.7686 |
