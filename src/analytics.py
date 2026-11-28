from __future__ import annotations

from typing import Any

from .schema import AuditResult, ClauseResult


def page_heatmap(audit: AuditResult) -> list[dict[str, Any]]:
    rows: dict[int, dict[str, Any]] = {}
    for result in audit.results:
        page = result.clause.page or 0
        row = rows.setdefault(
            page,
            {"page": page, "clauses": 0, "flagged": 0, "needs_review": 0, "high": 0, "max_risk": 0},
        )
        row["clauses"] += 1
        row["max_risk"] = max(row["max_risk"], result.risk_score)
        if result.flagged:
            row["flagged"] += 1
            row["needs_review"] += int(result.needs_review)
            row["high"] += int(result.risk_level == "high")
    return [rows[key] for key in sorted(rows)]


def priority_queue(audit: AuditResult, limit: int = 10) -> list[ClauseResult]:
    return sorted(
        audit.flagged,
        key=lambda result: (result.risk_score, not result.needs_review),
        reverse=True,
    )[:limit]


def review_summary(audit: AuditResult) -> dict[str, int]:
    return {
        "flagged": len(audit.flagged),
        "high_confidence": len(audit.high_confidence_flags),
        "needs_review": audit.needs_review_count,
        "reviewed": audit.reviewed_count,
        "confirmed": audit.confirmed_count,
    }
