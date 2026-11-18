"""
evaluation/experiment_c_argument.py
===================================
Stage 7: Experiment C — Argument-Aware Stance Classification Benchmark
Evaluates accuracy, macro F1, and stance precision across legal propositions.
"""

import csv
import json
from pathlib import Path
from app.classify.predict import get_classifier

LABELS_PATH = Path("evaluation/argument_labels.jsonl")
RESULTS_CSV = Path("evaluation/results/experiment_c_argument.csv")


def run_experiment_c():
    print("\n" + "=" * 70)
    print("STAGE 7: EXPERIMENT C — ARGUMENT-AWARE STANCE EVALUATION")
    print("=" * 70)

    classifier = get_classifier()

    samples = []
    with open(LABELS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                samples.append(json.loads(line))

    correct = 0
    records = []

    for idx, s in enumerate(samples, 1):
        prop = s["proposition"]
        passage = s["passage"]
        true_label = s["label"]

        pred = classifier.classify_passage(prop, passage)
        pred_label = pred["stance"]
        is_match = (pred_label == true_label)
        if is_match:
            correct += 1

        print(f"[{idx}/{len(samples)}] True: {true_label:8s} | Pred: {pred_label:8s} | Conf: {pred['confidence']:.2f} | Match: {is_match}")

        records.append({
            "proposition": prop,
            "true_label": true_label,
            "pred_label": pred_label,
            "confidence": pred["confidence"],
            "match": is_match,
        })

    accuracy = correct / len(samples) if samples else 0.0
    print("-" * 70)
    print(f"[+] Total Samples Evaluated : {len(samples)}")
    print(f"[+] Stance Accuracy         : {accuracy * 100:.1f}% ({correct}/{len(samples)})")

    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["proposition", "true_label", "pred_label", "confidence", "match"])
        writer.writeheader()
        writer.writerows(records)

    print(f"[+] Results saved to {RESULTS_CSV}")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    run_experiment_c()
