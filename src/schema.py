import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from .context import AuditContext
from .labels import CATEGORIES, DISPLAY_NAMES, SHORT_NAMES


@dataclass
class Clause:
    id: str
    text: str
    section: str = ""
    start_char: int = 0
    end_char: int = 0
    page: int | None = None


@dataclass
class TriggerSpan:
    text: str
    start: int
    end: int
    category: str
    weight: float
    reason: str


@dataclass
class ClauseResult:
    clause: Clause
    category: str
    confidence: float
    risk_score: int
    risk_level: str
    triggers: list[TriggerSpan] = field(default_factory=list)
    explanation: str = ""
    model: str = "rules"
    secondary: tuple[str, float] | None = None
    probabilities: dict[str, float] = field(default_factory=dict)
    needs_review: bool = False
    review_reasons: list[str] = field(default_factory=list)
    review_decision: str = ""
    review_note: str = ""
    redline: str = ""
    citations: list[str] = field(default_factory=list)

    @property
    def flagged(self) -> bool:
        return self.category != "safe"

    @property
    def category_name(self) -> str:
        return DISPLAY_NAMES[self.category]


@dataclass
class AuditResult:
    source_name: str
    raw_text: str
    clean_text: str
    results: list[ClauseResult]
    safety_score: int
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    engine: str = "auto"
    notes: str = ""
    context: dict[str, str] = field(default_factory=lambda: AuditContext().to_dict())
    model_versions: dict[str, str] = field(default_factory=dict)
    source_kind: str = "text"
    integrity_sha256: str = ""

    @property
    def audit_context(self) -> AuditContext:
        return AuditContext.from_dict(self.context)

    @property
    def has_results(self) -> bool:
        return bool(self.results)

    @property
    def score_display(self) -> str:
        return str(self.safety_score) if self.has_results else "N/A"

    @property
    def flagged(self) -> list[ClauseResult]:
        return [result for result in self.results if result.flagged]

    @property
    def high_confidence_flags(self) -> list[ClauseResult]:
        return [result for result in self.flagged if not result.needs_review]

    @property
    def needs_review_count(self) -> int:
        return sum(1 for result in self.flagged if result.needs_review)

    @property
    def reviewed_count(self) -> int:
        return sum(1 for result in self.flagged if result.review_decision)

    @property
    def confirmed_count(self) -> int:
        return sum(1 for result in self.flagged if result.review_decision == "accept")

    @property
    def top_issues(self) -> list[tuple[str, str, int]]:
        totals: dict[str, int] = {}
        for result in self.flagged:
            totals[result.category] = totals.get(result.category, 0) + 1
        ranked = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:10]
        return [(SHORT_NAMES.get(category, category), category, count) for category, count in ranked]

    @property
    def counts(self) -> dict[str, int]:
        counts = {category: 0 for category in CATEGORIES}
        for result in self.results:
            counts[result.category] += 1
        return counts

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["counts"] = self.counts
        payload["flagged_count"] = len(self.flagged)
        payload["high_confidence_flags"] = len(self.high_confidence_flags)
        payload["needs_review_count"] = self.needs_review_count
        if not self.integrity_sha256:
            digest_source = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
            payload["integrity_sha256"] = hashlib.sha256(digest_source).hexdigest()
        return payload
