import html
from collections import defaultdict

from .schema import TriggerSpan


def merge_spans(triggers: list[TriggerSpan]) -> list[TriggerSpan]:
    if not triggers:
        return []
    ordered = sorted(triggers, key=lambda trigger: (trigger.start, trigger.end))
    merged = []
    current = ordered[0]
    for trigger in ordered[1:]:
        if trigger.start <= current.end:
            current = TriggerSpan(
                text=current.text,
                start=current.start,
                end=max(current.end, trigger.end),
                category=current.category,
                weight=max(current.weight, trigger.weight),
                reason=current.reason,
            )
        else:
            merged.append(current)
            current = trigger
    merged.append(current)
    return merged


def highlighted_html(text: str, triggers: list[TriggerSpan], risk_level: str = "low") -> str:
    spans = merge_spans(triggers)
    if not spans:
        return html.escape(text)
    pieces = []
    cursor = 0
    css_level = "high" if risk_level == "high" else "medium" if risk_level == "medium" else "low"
    for span in spans:
        if span.start < cursor or span.end > len(text):
            continue
        pieces.append(html.escape(text[cursor : span.start]))
        phrase = html.escape(text[span.start : span.end])
        pieces.append(f'<mark class="hit hit-{css_level}" title="{html.escape(span.reason)}">{phrase}</mark>')
        cursor = span.end
    pieces.append(html.escape(text[cursor:]))
    return "".join(pieces)


def probability_rows(probabilities: dict[str, float]) -> str:
    if not probabilities:
        return ""
    rows = []
    for category, value in sorted(probabilities.items(), key=lambda item: item[1], reverse=True)[:3]:
        if value <= 0:
            continue
        width = max(2, min(100, round(value * 100)))
        rows.append(
            f'<div class="prob"><span>{html.escape(category.replace("_", " "))}</span>'
            f'<span class="bar"><i style="width:{width}%"></i></span>'
            f'<b>{value:.0%}</b></div>'
        )
    return "".join(rows)


def count_summary(counts: dict[str, int]) -> str:
    grouped = defaultdict(int)
    for key, value in counts.items():
        grouped[key.replace("_", " ")] += value
    return "".join(
        f'<span class="chip">{html.escape(key)}: <b>{value}</b></span>'
        for key, value in sorted(grouped.items(), key=lambda item: item[1], reverse=True)
    )
