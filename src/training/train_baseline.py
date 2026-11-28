import argparse
import json
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from ..labels import CATEGORIES
from .data import load_labeled_examples
from .metrics import classification_metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the TF-IDF + logistic regression baseline.")
    parser.add_argument("--output", default="artifacts/baseline.joblib")
    parser.add_argument("--metrics", default="artifacts/baseline_metrics.json")
    parser.add_argument("--no-cuad", action="store_true")
    args = parser.parse_args()

    data = load_labeled_examples(include_cuad=not args.no_cuad)
    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        min_df=2,
        max_features=60000,
        sublinear_tf=True,
        strip_accents="unicode",
    )
    features = vectorizer.fit_transform(data["train"]["text"])
    model = LogisticRegression(
        max_iter=1200,
        class_weight="balanced",
        C=4.0,
        solver="liblinear",
        random_state=42,
    )
    model.fit(features, data["train"]["label"])
    predictions = model.predict(vectorizer.transform(data["validation"]["text"]))
    metrics = classification_metrics(data["validation"]["label"], predictions, list(CATEGORIES))

    output = Path(args.output)
    metrics_path = Path(args.metrics)
    output.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": model,
            "vectorizer": vectorizer,
            "labels": list(model.classes_),
        },
        output,
    )
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Baseline macro-F1: {metrics['macro_f1']:.4f}")
    print(f"Saved baseline to {output}")


if __name__ == "__main__":
    main()
