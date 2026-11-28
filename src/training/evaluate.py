import argparse
import csv
import json
from pathlib import Path

from ..classifier import PredatoryClauseClassifier
from ..labels import CATEGORIES
from .data import load_benchmark_csv, load_labeled_examples
from .metrics import classification_metrics


def evaluate(name: str, texts: list[str], labels: list[str], classifier: PredatoryClauseClassifier) -> dict:
    predictions = [classifier.predict(text)["category"] for text in texts]
    return classification_metrics(labels, predictions, list(CATEGORIES))


def save_confusion_matrix(name: str, metrics: dict, folder: Path) -> None:
    path = folder / f"confusion_matrix_{name}.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["actual/predicted"] + list(metrics["labels"]))
        for label, row in zip(metrics["labels"], metrics["confusion_matrix"]):
            writer.writerow([label] + row)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare rule, baseline, and Legal-BERT classifiers.")
    parser.add_argument("--benchmark", help="CSV with text and label columns.")
    parser.add_argument("--baseline", default="artifacts/baseline.joblib")
    parser.add_argument("--transformer", default="artifacts/legal_bert")
    parser.add_argument("--output", default="artifacts/evaluation.json")
    parser.add_argument("--no-cuad", action="store_true")
    args = parser.parse_args()

    if args.benchmark:
        texts, labels = load_benchmark_csv(args.benchmark)
    else:
        data = load_labeled_examples(include_cuad=not args.no_cuad)
        texts, labels = data["validation"]["text"], data["validation"]["label"]

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    results = {}
    configurations = [
        ("rules", "rules", None, None),
        ("tfidf_logreg", "baseline", args.baseline, None),
        ("legal_bert", "transformer", None, args.transformer),
    ]
    for name, engine, baseline, transformer in configurations:
        if engine == "baseline" and not Path(baseline or "").exists():
            continue
        if engine == "transformer" and not Path(transformer or "").exists():
            continue
        classifier = PredatoryClauseClassifier(
            engine=engine,
            baseline_path=baseline,
            transformer_path=transformer,
        )
        metrics = evaluate(name, texts, labels, classifier)
        results[name] = metrics
        save_confusion_matrix(name, metrics, output_path.parent)
        print(f"{name}: macro-F1={metrics['macro_f1']:.4f}, accuracy={metrics['accuracy']:.4f}")

    output_path.write_text(
        json.dumps({"samples": len(texts), "models": results}, indent=2),
        encoding="utf-8",
    )
    print(f"Saved evaluation to {output_path}")


if __name__ == "__main__":
    main()
