from .context import AuditContext
from .labels import Category

TOPICS = {
    Category.UNILATERAL_TERMINATION.value: (
        "Indian Contract Act, 1872 - requirement for lawful and reasonable contract terms",
        "Consumer Protection Act, 2019 - unfair trade practice and consumer fairness principles",
    ),
    Category.UNILATERAL_AMENDMENT.value: (
        "Indian Contract Act, 1872 - consent and variation of contract terms",
        "Consumer Protection Act, 2019 - transparency and unfair trade practice principles",
    ),
    Category.FORCED_ARBITRATION.value: (
        "Arbitration and Conciliation Act, 1996 - validity and fairness of arbitration agreements",
        "Code of Civil Procedure, 1908 - access to ordinary civil forums",
    ),
    Category.DATA_OWNERSHIP.value: (
        "Digital Personal Data Protection Act, 2023 - consent, purpose limitation, and data principal rights",
        "Indian Contract Act, 1872 - fairness of one-sided contractual terms",
    ),
    Category.LIABILITY_PENALTY.value: (
        "Indian Contract Act, 1872 - compensation and limitation of liability principles",
        "Consumer Protection Act, 2019 - unfair contract terms and deficiency of service",
    ),
    Category.AUTO_RENEWAL.value: (
        "Consumer Protection Act, 2019 - transparency in recurring charges and unfair trade practice",
    ),
    Category.NON_COMPETE.value: (
        "Indian Contract Act, 1872, Section 28 - agreements in restraint of trade",
    ),
    Category.CONFIDENTIALITY_OVERREACH.value: (
        "Indian Contract Act, 1872 - reasonableness of contractual restraints",
    ),
    Category.IP_ASSIGNMENT.value: (
        "Indian Copyright Act, 1957 - assignment and licensing of works",
        "Patents Act, 1970 - assignment of inventions where applicable",
    ),
    Category.DATA_RETENTION.value: (
        "Digital Personal Data Protection Act, 2023 - retention, deletion, and data principal rights",
    ),
    Category.UNILATERAL_AUDIT.value: (
        "Indian Contract Act, 1872 - reasonableness and reciprocity of contractual rights",
    ),
    Category.ASSIGNMENT_CONTROL.value: (
        "Indian Contract Act, 1872 - assignment of contractual rights and liabilities",
    ),
    Category.CLASS_ACTION_WAIVER.value: (
        "Consumer Protection Act, 2019 - consumer collective redress principles",
    ),
    Category.NOTICE_CURE.value: (
        "Indian Contract Act, 1872 - notice and breach consequences",
    ),
    Category.HIDDEN_FEES.value: (
        "Consumer Protection Act, 2019 - disclosure and unfair trade practice principles",
    ),
}


def citations_for(category: str, jurisdiction: str = "India") -> list[str]:
    if jurisdiction != "India":
        return [
            f"Verify local law for: {category.replace('_', ' ')}. Citation database is India-first and topic-only."
        ]
    topics = TOPICS.get(category, ())
    return [f"Verify before relying: {topic}." for topic in topics]
