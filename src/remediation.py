from typing import Iterable

from .context import AuditContext
from .labels import Category, SHORT_NAMES
from .schema import ClauseResult

REDLINES = {
    Category.UNILATERAL_TERMINATION.value: (
        "Suggested rewrite: Either party may terminate for material breach after 30 days' written notice "
        "and a reasonable opportunity to cure. Immediate suspension is allowed only for fraud, security risk, "
        "or unlawful use, with a written explanation and appeal route."
    ),
    Category.UNILATERAL_AMENDMENT.value: (
        "Suggested rewrite: Material changes require 30 days' advance written notice and your express consent. "
        "Continued use after notice does not by itself count as acceptance."
    ),
    Category.FORCED_ARBITRATION.value: (
        "Suggested rewrite: Disputes may be brought before a mutually agreed forum. Any arbitration must be by "
        "written agreement after the dispute arises, with a neutral seat, shared costs, and no waiver of statutory rights."
    ),
    Category.DATA_OWNERSHIP.value: (
        "Suggested rewrite: You retain ownership of your content and data. The provider receives a limited, "
        "non-exclusive license only to deliver the service, ending when the service ends, except where retention is legally required."
    ),
    Category.LIABILITY_PENALTY.value: (
        "Suggested rewrite: Neither party excludes liability for fraud, willful misconduct, death, personal injury, "
        "or statutory rights. Any cap must be proportionate to the loss and stated clearly before acceptance."
    ),
    Category.AUTO_RENEWAL.value: (
        "Suggested rewrite: Renewal occurs only after an explicit reminder 30 days before the renewal date. "
        "You may cancel in one simple step before renewal without penalty."
    ),
    Category.NON_COMPETE.value: (
        "Suggested rewrite: Remove the non-compete. If a narrow restriction is essential, limit it to 3-6 months, "
        "a defined geography, a defined client list, and paid consideration during the restriction."
    ),
    Category.CONFIDENTIALITY_OVERREACH.value: (
        "Suggested rewrite: Confidentiality excludes information already public, independently developed, legally required "
        "to be disclosed, or shared with lawyers, regulators, courts, or tax advisers. The duty ends after a fixed period."
    ),
    Category.IP_ASSIGNMENT.value: (
        "Suggested rewrite: You retain ownership of pre-existing and independently created work. Any assignment of "
        "work product must identify the work, be limited to work made for the engagement, and include a license-back."
    ),
    Category.DATA_RETENTION.value: (
        "Suggested rewrite: Personal data is kept only for the stated purpose and deleted within a fixed period after "
        "account closure or request, subject to legal retention duties. Deletion must be confirmed in writing."
    ),
    Category.UNILATERAL_AUDIT.value: (
        "Suggested rewrite: Audits or inspections require reasonable written notice, business hours, confidentiality, "
        "and your right to accompany the inspector. Emergency entry must be justified in writing."
    ),
    Category.ASSIGNMENT_CONTROL.value: (
        "Suggested rewrite: Neither party may assign the agreement without the other's written consent, except to a "
        "successor with equivalent obligations after notice and an opportunity to object."
    ),
    Category.CLASS_ACTION_WAIVER.value: (
        "Suggested rewrite: No clause waives statutory collective redress, consumer forums, or the right to join "
        "a class or representative action where local law permits it."
    ),
    Category.NOTICE_CURE.value: (
        "Suggested rewrite: Before termination or penalty, the non-breaching party must give written notice describing "
        "the breach and at least 15 days to cure, except for irreparable harm."
    ),
    Category.HIDDEN_FEES.value: (
        "Suggested rewrite: All fees, charges, interest, and forfeitures must be disclosed before acceptance with the "
        "calculation method, refund rules, and a prominent payment schedule."
    ),
}


def redline_for(category: str, clause_text: str, context: AuditContext | None = None) -> str:
    base = REDLINES.get(category, "Suggested rewrite: Ask for a clearer, mutual clause with notice, limits, and an exit route.")
    if context and context.user_role in {"consumer", "tenant", "employee"}:
        return base + " Keep the wording mutual and preserve statutory rights."
    return base


def checklist_for(flags: Iterable[ClauseResult]) -> list[str]:
    seen: set[str] = set()
    checklist = []
    for result in flags:
        if result.category in seen:
            continue
        seen.add(result.category)
        label = SHORT_NAMES.get(result.category, result.category.replace("_", " "))
        checklist.append(f"- [ ] {label}: ask for the suggested rewrite before signing.")
    return checklist
