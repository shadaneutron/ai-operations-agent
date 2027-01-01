"""Run classification and retrieval evaluation against the real public-source corpus.

Usage from backend/: python -m evaluation.run_evaluation
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.ingest_vodafone import load_snapshot
from app.models import Workspace
from app.services.classifier import classify_request
from app.services.documents import ingest_document, search_documents

HERE = Path(__file__).parent


def classification_metrics(filename: str = "classification.jsonl") -> dict:
    rows = [json.loads(line) for line in (HERE / filename).read_text().splitlines() if line]
    labels = sorted({row["category"] for row in rows})
    confusion: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    correct = 0
    for row in rows:
        predicted = classify_request(row["subject"], row["body"]).category
        confusion[row["category"]][predicted] += 1
        correct += int(predicted == row["category"])

    per_category = {}
    for label in labels:
        tp = confusion[label][label]
        fp = sum(confusion[other][label] for other in labels if other != label)
        fn = sum(count for predicted, count in confusion[label].items() if predicted != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_category[label] = {
            "precision": round(precision, 3),
            "recall": round(recall, 3),
            "f1": round(f1, 3),
            "support": sum(confusion[label].values()),
        }
    return {
        "examples": len(rows),
        "accuracy": round(correct / len(rows), 3),
        "macro_f1": round(sum(item["f1"] for item in per_category.values()) / len(labels), 3),
        "per_category": per_category,
    }


def retrieval_metrics(k: int = 3) -> dict:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    workspace = Workspace(name="Evaluation", slug="evaluation")
    db.add(workspace)
    db.flush()
    for doc in load_snapshot():
        ingest_document(
            db,
            workspace.id,
            doc["title"],
            doc["slug"],
            doc["content"],
            source_url=doc["source_url"],
            language=doc["language"],
        )
    db.commit()

    queries = json.loads((HERE / "retrieval.json").read_text())
    hits_at_k = 0
    reciprocal_ranks = []
    details = []
    for item in queries:
        results = search_documents(db, workspace.id, item["query"], limit=k)
        titles = [result["document_title"] for result in results]
        rank = titles.index(item["expected_title"]) + 1 if item["expected_title"] in titles else 0
        hits_at_k += int(rank > 0)
        reciprocal_ranks.append(1 / rank if rank else 0.0)
        details.append({"query": item["query"], "expected": item["expected_title"], "rank": rank, "top": titles})
    return {
        "queries": len(queries),
        f"recall_at_{k}": round(hits_at_k / len(queries), 3),
        "mrr": round(sum(reciprocal_ranks) / len(queries), 3),
        "details": details,
    }


def main() -> None:
    report = {
        "curated_mixed_classification": classification_metrics(),
        "curated_arabic_egyptian_classification": classification_metrics("arabic_egyptian.jsonl"),
        "retrieval": retrieval_metrics(),
    }
    external_metrics = HERE.parent / "models" / "ticket_classifier_metrics.json"
    if external_metrics.exists():
        report["external_kaggle_held_out"] = json.loads(external_metrics.read_text())
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
