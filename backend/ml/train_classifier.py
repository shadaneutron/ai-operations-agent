"""Train a lightweight TF-IDF + logistic-regression ticket classifier.

Example:
  python -m ml.train_classifier --csv data/raw/dataset-tickets-multi-lang-4-20k.csv
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from app.services.text import normalize_text
from ml.dataset import load_tickets

BACKEND_DIR = Path(__file__).resolve().parents[1]


def build_pipeline() -> Pipeline:
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    preprocessor=normalize_text,
                    ngram_range=(1, 2),
                    min_df=2,
                    max_features=60000,
                    sublinear_tf=True,
                ),
            ),
            (
                "classifier",
                LogisticRegression(max_iter=1000, class_weight="balanced", alpha=0.25),
            ),
        ]
    )


def train(csv_path: Path, model_path: Path, metrics_path: Path) -> dict:
    frame = load_tickets(csv_path)
    counts = frame["category"].value_counts()
    usable = counts[counts >= 20].index
    frame = frame[frame["category"].isin(usable)].reset_index(drop=True)
    if len(frame) < 100:
        raise ValueError("Not enough labeled rows after cleaning/category mapping")

    train_frame, test_frame = train_test_split(
        frame,
        test_size=0.2,
        random_state=42,
        stratify=frame["category"],
    )
    model = build_pipeline()
    model.fit(train_frame["text"], train_frame["category"])
    predictions = model.predict(test_frame["text"])
    report = classification_report(test_frame["category"], predictions, output_dict=True, zero_division=0)
    metrics = {
        "dataset": "Tobias Bueck Multilingual Customer Support Tickets (Kaggle, CC BY 4.0)",
        "rows_after_cleaning": int(len(frame)),
        "train_rows": int(len(train_frame)),
        "test_rows": int(len(test_frame)),
        "languages": frame["language"].value_counts().to_dict(),
        "category_counts": frame["category"].value_counts().to_dict(),
        "accuracy": round(float(accuracy_score(test_frame["category"], predictions)), 4),
        "macro_f1": round(float(report["macro avg"]["f1-score"]), 4),
        "per_category": {
            label: {
                "precision": round(float(values["precision"]), 4),
                "recall": round(float(values["recall"]), 4),
                "f1": round(float(values["f1-score"]), 4),
                "support": int(values["support"]),
            }
            for label, values in report.items()
            if label in set(frame["category"])
        },
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_path)
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2))
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--model", type=Path, default=BACKEND_DIR / "models" / "ticket_classifier.joblib")
    parser.add_argument("--metrics", type=Path, default=BACKEND_DIR / "models" / "ticket_classifier_metrics.json")
    args = parser.parse_args()
    metrics = train(args.csv, args.model, args.metrics)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
