from __future__ import annotations

from dataclasses import dataclass, field

from .labels import DISPLAY_NAMES, SHORT_NAMES
from .schema import AuditResult, ClauseResult

STOPWORDS = {
    "a", "about", "all", "am", "an", "and", "any", "are", "can", "could", "did", "do", "does",
    "for", "from", "has", "have", "how", "i", "in", "into", "is", "it", "may", "me", "my", "of",
    "on", "or", "our", "show", "that", "the", "their", "there", "these", "they", "this", "to",
    "under", "was", "we", "were", "what", "when", "where", "which", "who", "why", "will", "with",
    "you", "your",
}

CATEGORY_WORDS = {
    "terminate": "unilateral_termination",
    "termination": "unilateral_termination",
    "suspend": "unilateral_termination",
    "change": "unilateral_amendment",
    "amend": "unilateral_amendment",
    "arbitration": "forced_arbitration",
    "court": "forced_arbitration",
    "data": "data_ownership",
    "share": "data_ownership",
    "license": "data_ownership",
    "liability": "liability_penalty",
    "damages": "liability_penalty",
    "fee": "hidden_fees",
    "fees": "hidden_fees",
    "renew": "auto_renewal",
    "renewal": "auto_renewal",
    "compete": "non_compete",
    "confidential": "confidentiality_overreach",
    "work": "ip_assignment",
    "assign": "ip_assignment",
    "retain": "data_retention",
    "delete": "data_retention",
    "inspect": "unilateral_audit",
    "entry": "unilateral_audit",
    "transfer": "assignment_control",
    "class": "class_action_waiver",
    "notice": "notice_cure",
    "cure": "notice_cure",
}


@dataclass
class AnswerEvidence:
    clause_id: str
    page: int | None
    category: str
    quote: str
    score: float


@dataclass
class DocumentAnswer:
    question: str
    answer: str
    evidence: list[AnswerEvidence] = field(default_factory=list)


def _tokens(text: str) -> set[str]:
    return {token for token in text.lower().replace("_", " ").split() if token not in STOPWORDS and len(token) > 2}


def answer_question(audit: AuditResult, question: str, limit: int = 5) -> DocumentAnswer:
    question_tokens = _tokens(question)
    wanted_categories = {
        CATEGORY_WORDS[token]
        for token in question_tokens
        if token in CATEGORY_WORDS
    }
    for category, words in SHORT_NAMES.items():
        if any(word in question.lower() for word in words.lower().split()):
            wanted_categories.add(category)

    scored: list[tuple[float, ClauseResult]] = []
    for result in audit.results:
        text_tokens = _tokens(f"{result.clause.text} {result.explanation} {result.category_name}")
        overlap = len(question_tokens & text_tokens)
        score = float(overlap)
        if result.category in wanted_categories:
            score += 3.0
        if result.flagged:
            score += 1.0
        score += result.risk_score / 100
        if score > 0:
            scored.append((score, result))

    scored.sort(key=lambda item: item[0], reverse=True)
    top = scored[:limit]
    evidence = [
        AnswerEvidence(
            clause_id=result.clause.id,
            page=result.clause.page,
            category=result.category,
            quote=" ".join(result.clause.text.split())[:280],
            score=score,
        )
        for score, result in top
    ]
    if not top:
        answer = "No clause matched that question. Try asking about termination, fees, arbitration, data, notice, or renewal."
    else:
        labels = ", ".join(
            f"{result.clause.id} ({DISPLAY_NAMES[result.category]}, page {result.clause.page or 'n/a'})"
            for _, result in top[:3]
        )
        answer = f"Most relevant clauses: {labels}. Read the quoted evidence below before deciding what to do."
    return DocumentAnswer(question=question, answer=answer, evidence=evidence)
