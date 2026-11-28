import argparse
import json
from pathlib import Path

import torch
from sklearn.utils.class_weight import compute_class_weight
from torch.utils.data import DataLoader, Dataset

from ..labels import CATEGORIES
from .data import load_labeled_examples
from .metrics import classification_metrics

MODEL_NAME = "nlpaueb/legal-bert-base-uncased"


class ClauseDataset(Dataset):
    def __init__(self, encodings, labels: list[str]):
        self.encodings = encodings
        self.labels = [CATEGORIES.index(label) for label in labels]

    def __len__(self) -> int:
        return len(self.labels)

    def __getitem__(self, index: int) -> dict:
        return {
            "input_ids": self.encodings["input_ids"][index],
            "attention_mask": self.encodings["attention_mask"][index],
            "labels": torch.tensor(self.labels[index], dtype=torch.long),
        }


def collate(batch: list[dict]) -> dict:
    return {key: torch.stack([item[key] for item in batch]) for key in batch[0]}


def evaluate(model, loader, device):
    model.eval()
    true_labels = []
    predictions = []
    with torch.no_grad():
        for batch in loader:
            inputs = {key: value.to(device) for key, value in batch.items() if key != "labels"}
            logits = model(**inputs).logits
            true_labels.extend(batch["labels"].tolist())
            predictions.extend(torch.argmax(logits, dim=-1).cpu().tolist())
    metrics = classification_metrics(true_labels, predictions, list(range(len(CATEGORIES))))
    return metrics, true_labels, predictions


def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune Legal-BERT for predatory clause classification.")
    parser.add_argument("--output", default="artifacts/legal_bert")
    parser.add_argument("--metrics", default="artifacts/legal_bert_metrics.json")
    parser.add_argument("--model", default=MODEL_NAME)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--no-cuad", action="store_true")
    args = parser.parse_args()

    try:
        from transformers import (
            AutoModelForSequenceClassification,
            AutoTokenizer,
            get_linear_schedule_with_warmup,
        )
    except ImportError as error:
        raise SystemExit("Install transformers and datasets before running this script.") from error

    data = load_labeled_examples(include_cuad=not args.no_cuad)
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    train_encodings = tokenizer(
        data["train"]["text"],
        truncation=True,
        padding="max_length",
        max_length=args.max_length,
        return_tensors="pt",
    )
    val_encodings = tokenizer(
        data["validation"]["text"],
        truncation=True,
        padding="max_length",
        max_length=args.max_length,
        return_tensors="pt",
    )
    train_loader = DataLoader(
        ClauseDataset(train_encodings, data["train"]["label"]),
        batch_size=args.batch_size,
        shuffle=True,
        collate_fn=collate,
    )
    val_loader = DataLoader(
        ClauseDataset(val_encodings, data["validation"]["label"]),
        batch_size=args.batch_size,
        collate_fn=collate,
    )

    id2label = {index: label for index, label in enumerate(CATEGORIES)}
    label2id = {label: index for index, label in id2label.items()}
    model = AutoModelForSequenceClassification.from_pretrained(
        args.model,
        num_labels=len(CATEGORIES),
        id2label=id2label,
        label2id=label2id,
        ignore_mismatched_sizes=True,
    )
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)

    class_weights = compute_class_weight(
        class_weight="balanced",
        classes=list(range(len(CATEGORIES))),
        y=[CATEGORIES.index(label) for label in data["train"]["label"]],
    )
    loss_fn = torch.nn.CrossEntropyLoss(weight=torch.tensor(class_weights, dtype=torch.float, device=device))
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate)
    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=max(1, int(0.1 * len(train_loader) * args.epochs)),
        num_training_steps=len(train_loader) * args.epochs,
    )

    history = []
    best_f1 = -1.0
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    for epoch in range(1, args.epochs + 1):
        model.train()
        running_loss = 0.0
        for batch in train_loader:
            inputs = {key: value.to(device) for key, value in batch.items() if key != "labels"}
            labels = batch["labels"].to(device)
            optimizer.zero_grad()
            logits = model(**inputs).logits
            loss = loss_fn(logits, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            running_loss += float(loss.item())
        metrics, _, _ = evaluate(model, val_loader, device)
        history.append({"epoch": epoch, "train_loss": running_loss / len(train_loader), "macro_f1": metrics["macro_f1"]})
        print(f"Epoch {epoch}: loss={history[-1]['train_loss']:.4f} macro_f1={metrics['macro_f1']:.4f}")
        if metrics["macro_f1"] > best_f1:
            best_f1 = metrics["macro_f1"]
            model.save_pretrained(output)
            tokenizer.save_pretrained(output)

    final_metrics, _, _ = evaluate(model, val_loader, device)
    final_metrics["history"] = history
    Path(args.metrics).write_text(json.dumps(final_metrics, indent=2), encoding="utf-8")
    print(f"Best macro-F1: {best_f1:.4f}")
    print(f"Saved Legal-BERT model to {output}")


if __name__ == "__main__":
    main()
