import argparse
import json
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from ..labels import CATEGORIES
from ..storage import export_feedback_jsonl


def feedback_examples(path: Path | None) -> tuple[list[str], list[str]]:
    raw = path.read_bytes() if path else export_feedback_jsonl()
    texts: list[str] = []
    labels: list[str] = []
    for line in raw.decode("utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        decision = row.get("decision", "")
        category = row.get("category", "safe")
        if decision in {"accept", "needs_lawyer"} and category in CATEGORIES:
            texts.append(row.get("quote", ""))
            labels.append(category)
        elif decision == "reject":
            texts.append(row.get("quote", ""))
            labels.append("safe")
    return texts, labels


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a baseline from human-reviewed feedback.")
    parser.add_argument("--feedback", default="", help="Path to feedback JSONL; blank uses the local database.")
    parser.add_argument("--output", default="artifacts/feedback_baseline.joblib")
    args = parser.parse_args()

    feedback_path = Path(args.feedback) if args.feedback else None
    texts, labels = feedback_examples(feedback_path)
    if len(set(labels)) < 2:
        raise SystemExit("Need at least two reviewed labels before training from feedback.")

    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True, strip_accents="unicode")
    features = vectorizer.fit_transform(texts)
    model = LogisticRegression(max_iter=1200, class_weight="balanced", C=4.0, solver="liblinear", random_state=42)
    model.fit(features, labels)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "vectorizer": vectorizer, "labels": list(model.classes_)}, output)
    print(f"Trained on {len(texts)} reviewed clauses across {len(set(labels))} labels.")
    print(f"Saved feedback baseline to {output}")


if __name__ == "__main__":
    main()
