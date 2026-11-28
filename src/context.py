from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


CONTEXT_OPTIONS = {
    "jurisdiction": ("India", "Other"),
    "document_type": ("general", "loan", "rental", "employment", "saas", "marketplace"),
    "user_role": ("consumer", "business", "employee", "tenant"),
    "risk_tolerance": ("strict", "balanced", "relaxed"),
    "language": ("English", "Hindi", "Hinglish"),
}

DOCUMENT_BOOSTS = {
    "loan": {"hidden_fees": 1.35, "data_ownership": 1.2, "data_retention": 1.2, "auto_renewal": 1.1},
    "rental": {"unilateral_audit": 1.5, "hidden_fees": 1.2, "notice_cure": 1.2},
    "employment": {"non_compete": 1.6, "ip_assignment": 1.3, "notice_cure": 1.2},
    "saas": {"auto_renewal": 1.35, "unilateral_amendment": 1.2, "data_retention": 1.15},
    "marketplace": {"hidden_fees": 1.25, "data_ownership": 1.2, "assignment_control": 1.15},
}

ROLE_BOOSTS = {
    "consumer": 1.18,
    "tenant": 1.15,
    "employee": 1.12,
    "business": 0.96,
}

TOLERANCE_FACTORS = {
    "strict": 1.18,
    "balanced": 1.0,
    "relaxed": 0.84,
}


@dataclass(frozen=True)
class AuditContext:
    jurisdiction: str = "India"
    document_type: str = "general"
    user_role: str = "consumer"
    risk_tolerance: str = "balanced"
    language: str = "English"

    @classmethod
    def from_dict(cls, data: dict[str, Any] | "AuditContext" | None) -> "AuditContext":
        if isinstance(data, AuditContext):
            return data
        if not data:
            return cls()
        return cls(
            jurisdiction=str(data.get("jurisdiction", "India")),
            document_type=str(data.get("document_type", "general")),
            user_role=str(data.get("user_role", "consumer")),
            risk_tolerance=str(data.get("risk_tolerance", "balanced")),
            language=str(data.get("language", "English")),
        )

    def to_dict(self) -> dict[str, str]:
        return asdict(self)

    def factor(self, category: str) -> float:
        factor = TOLERANCE_FACTORS.get(self.risk_tolerance, 1.0)
        factor *= ROLE_BOOSTS.get(self.user_role, 1.0)
        if self.jurisdiction == "India":
            factor *= 1.03
        factor *= DOCUMENT_BOOSTS.get(self.document_type, {}).get(category, 1.0)
        return round(factor, 4)

    def review_threshold(self) -> float:
        return {
            "strict": 0.74,
            "balanced": 0.66,
            "relaxed": 0.58,
        }.get(self.risk_tolerance, 0.66)
