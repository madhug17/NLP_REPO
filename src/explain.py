from dataclasses import dataclass
from pathlib import Path

import torch

from .labels import CATEGORIES, Category

ALIASES = {
    "unilateral_termination": Category.UNILATERAL_TERMINATION.value,
    "unilateral termination": Category.UNILATERAL_TERMINATION.value,
    "unilateral_amendment": Category.UNILATERAL_AMENDMENT.value,
    "unilateral change": Category.UNILATERAL_AMENDMENT.value,
    "unilateral terms change": Category.UNILATERAL_AMENDMENT.value,
    "forced_arbitration": Category.FORCED_ARBITRATION.value,
    "arbitration": Category.FORCED_ARBITRATION.value,
    "jurisdiction": Category.FORCED_ARBITRATION.value,
    "choice_of_law": Category.FORCED_ARBITRATION.value,
    "choice of law": Category.FORCED_ARBITRATION.value,
    "content_removal": Category.DATA_OWNERSHIP.value,
    "data_ownership": Category.DATA_OWNERSHIP.value,
    "contract_by_using": Category.DATA_OWNERSHIP.value,
    "liability_penalty": Category.LIABILITY_PENALTY.value,
    "limitation_of_liability": Category.LIABILITY_PENALTY.value,
    "limitation of liability": Category.LIABILITY_PENALTY.value,
    "safe": Category.SAFE.value,
    "other": Category.SAFE.value,
    "standard": Category.SAFE.value,
}


@dataclass
class TokenAttribution:
    text: str
    start: int
    end: int
    score: float


class TransformerExplainer:
    def __init__(self, model_path: str, max_length: int = 256):
        try:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
        except ImportError as error:
            raise RuntimeError("Install transformers to use the Legal-BERT engine.") from error
        if not Path(model_path).exists():
            raise FileNotFoundError(model_path)
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_path)
        self.model.eval()
        self.max_length = max_length
        self.labels = self._resolve_labels(self.model.config.id2label)

    @staticmethod
    def _resolve_labels(id2label) -> list[str]:
        labels = []
        for index in range(len(id2label)):
            raw = str(id2label.get(index, CATEGORIES[index % len(CATEGORIES)])).lower().strip()
            labels.append(ALIASES.get(raw, CATEGORIES[index % len(CATEGORIES)]))
        return labels

    def _encode(self, text: str):
        encoded = self.tokenizer(
            text,
            return_tensors="pt",
            return_offsets_mapping=True,
            truncation=True,
            max_length=self.max_length,
        )
        offsets = encoded.pop("offset_mapping")[0].tolist()
        return encoded, offsets

    def predict(self, text: str) -> tuple[str, float, dict[str, float]]:
        encoded, _ = self._encode(text)
        with torch.no_grad():
            logits = self.model(**encoded).logits
        raw = torch.softmax(logits[0], dim=-1).tolist()
        aggregated = {category: 0.0 for category in CATEGORIES}
        for index, probability in enumerate(raw):
            if index < len(self.labels):
                aggregated[self.labels[index]] += float(probability)
        best = max(CATEGORIES, key=lambda category: aggregated[category])
        return best, aggregated[best], aggregated

    def attribute(self, text: str, top_k: int = 8) -> list[TokenAttribution]:
        encoded, offsets = self._encode(text)
        with torch.no_grad():
            output = self.model(**encoded, output_attentions=True)
        if not output.attentions:
            return []
        attention = output.attentions[-1][0].mean(dim=0)[0]
        scores = attention[1:-1].tolist()
        pairs = []
        for score, offset in zip(scores, offsets[1:-1]):
            start, end = int(offset[0]), int(offset[1])
            if end <= start or start >= len(text):
                continue
            pairs.append(TokenAttribution(text[start:end], start, end, float(score)))
        merged: dict[tuple[int, int], TokenAttribution] = {}
        for pair in pairs:
            key = (pair.start, pair.end)
            if key not in merged:
                merged[key] = pair
            else:
                merged[key].score = max(merged[key].score, pair.score)
        ranked = sorted(merged.values(), key=lambda item: item.score, reverse=True)[:top_k]
        if not ranked:
            return []
        highest = ranked[0].score or 1.0
        for item in ranked:
            item.score = round(item.score / highest, 4)
        return ranked
