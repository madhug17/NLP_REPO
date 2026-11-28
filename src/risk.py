from .context import AuditContext
from .labels import Category, SEVERITY
from .schema import Clause, ClauseResult


def risk_level(score: int) -> str:
    if score >= 65:
        return "high"
    if score >= 30:
        return "medium"
    return "low"


def score_clause(
    category: str,
    confidence: float,
    trigger_count: int,
    context: AuditContext | None = None,
    needs_review: bool = False,
) -> int:
    if category == Category.SAFE.value:
        return max(1, min(14, round((1 - confidence) * 22)))
    evidence_boost = min(1.18, 1 + max(0, trigger_count - 1) * 0.05)
    context_factor = context.factor(category) if context else 1.0
    review_factor = 0.92 if needs_review else 1.0
    score = SEVERITY.get(category, 0.7) * confidence * 100 * evidence_boost * context_factor * review_factor
    return max(1, min(99, round(score)))


def assess_clause(
    clause: Clause,
    prediction: dict,
    context: AuditContext | None = None,
) -> ClauseResult:
    category = prediction["category"]
    confidence = float(prediction["confidence"])
    triggers = prediction.get("triggers", [])
    needs_review = bool(prediction.get("review_required", False))
    score = score_clause(category, confidence, len(triggers), context, needs_review)
    from .translator import plain_english_warning

    return ClauseResult(
        clause=clause,
        category=category,
        confidence=confidence,
        risk_score=score,
        risk_level=risk_level(score),
        triggers=sorted(triggers, key=lambda item: item.weight, reverse=True),
        explanation=plain_english_warning(category, clause.text, triggers),
        model=prediction.get("engine", "rules"),
        secondary=prediction.get("secondary"),
        probabilities=prediction.get("probabilities", {}),
        needs_review=needs_review,
        review_reasons=list(prediction.get("review_reasons", [])),
    )


def overall_safety_score(results: list[ClauseResult], context: AuditContext | None = None) -> int:
    if not results:
        return 0
    deduction = 0.0
    for result in results:
        if not result.flagged:
            continue
        weight = {"high": 14, "medium": 6, "low": 2}[result.risk_level]
        certainty = 0.55 + 0.45 * result.confidence
        if result.needs_review:
            certainty *= 0.5
        deduction += weight * certainty
    if context and context.risk_tolerance == "relaxed":
        deduction *= 0.9
    return max(0, min(100, round(100 - deduction)))
