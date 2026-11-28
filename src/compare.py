from __future__ import annotations

from dataclasses import dataclass, field

from .schema import AuditResult, ClauseResult


def _fingerprint(text: str) -> str:
    return " ".join(text.lower().split())


@dataclass
class AuditComparison:
    added_flags: list[ClauseResult] = field(default_factory=list)
    removed_flags: list[ClauseResult] = field(default_factory=list)
    shared_flags: list[ClauseResult] = field(default_factory=list)

    @property
    def changed_risk(self) -> int:
        return len(self.added_flags) + len(self.removed_flags)


def compare_audits(old: AuditResult, new: AuditResult) -> AuditComparison:
    old_flags = {_fingerprint(result.clause.text): result for result in old.flagged}
    new_flags = {_fingerprint(result.clause.text): result for result in new.flagged}
    added = [result for key, result in new_flags.items() if key not in old_flags]
    removed = [result for key, result in old_flags.items() if key not in new_flags]
    shared = [result for key, result in new_flags.items() if key in old_flags]
    return AuditComparison(added_flags=added, removed_flags=removed, shared_flags=shared)
