from pathlib import Path

UNFAIR_TOS_MAP = {
    0: "liability_penalty",
    1: "data_ownership",
    2: "unilateral_amendment",
    3: "forced_arbitration",
    4: "data_ownership",
    5: "forced_arbitration",
    6: "safe",
    7: "unilateral_termination",
    8: "forced_arbitration",
}

CUAD_MAP = {
    "Governing Law": "forced_arbitration",
    "Renewal Term": "liability_penalty",
    "Notice Period To Terminate Renewal": "liability_penalty",
    "Termination For Convenience": "unilateral_termination",
    "Ip Ownership Assignment": "data_ownership",
    "Joint Ip Ownership": "data_ownership",
    "License Grant": "data_ownership",
    "Non-Transferable License": "data_ownership",
    "Affiliate License-Licensor": "data_ownership",
    "Affiliate License-Licensee": "data_ownership",
    "Unlimited/All-You-Can-Eat-License": "data_ownership",
    "Irrevocable Or Perpetual License": "data_ownership",
    "Uncapped Liability": "liability_penalty",
    "Cap On Liability": "liability_penalty",
    "Liquidated Damages": "liability_penalty",
    "Covenant Not To Sue": "forced_arbitration",
    "Exclusivity": "liability_penalty",
    "Non-Compete": "liability_penalty",
    "No-Solicit Of Customers": "liability_penalty",
    "No-Solicit Of Employees": "liability_penalty",
}


def load_labeled_examples(include_cuad: bool = True):
    from datasets import load_dataset
    from sklearn.model_selection import train_test_split

    unfair = load_dataset("mteb/UnfairTOSLegalBenchClassification", split="test")
    rows = []
    for row in unfair:
        label = UNFAIR_TOS_MAP.get(int(row["label"]))
        text = str(row["text"]).strip()
        if label and text:
            rows.append((text, label))

    if include_cuad:
        cuad = load_dataset("dvgodoy/CUAD_v1_Contract_Understanding_clause_classification", split="train")
        for row in cuad:
            label = CUAD_MAP.get(str(row["label"]))
            text = str(row["clause"]).strip()
            if label and text:
                rows.append((text, label))

    texts = [text for text, _ in rows]
    labels = [label for _, label in rows]
    train_texts, val_texts, train_labels, val_labels = train_test_split(
        texts,
        labels,
        test_size=0.15,
        random_state=42,
        stratify=labels,
    )
    return {
        "train": {"text": list(train_texts), "label": list(train_labels)},
        "validation": {"text": list(val_texts), "label": list(val_labels)},
    }


def load_benchmark_csv(path: str) -> tuple[list[str], list[str]]:
    import csv

    texts = []
    labels = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            text = str(row.get("text", "")).strip()
            label = str(row.get("label", "")).strip()
            if text and label:
                texts.append(text)
                labels.append(label)
    return texts, labels
