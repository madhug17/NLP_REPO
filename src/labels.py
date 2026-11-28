from enum import Enum


class Category(str, Enum):
    UNILATERAL_TERMINATION = "unilateral_termination"
    UNILATERAL_AMENDMENT = "unilateral_amendment"
    FORCED_ARBITRATION = "forced_arbitration"
    DATA_OWNERSHIP = "data_ownership"
    LIABILITY_PENALTY = "liability_penalty"
    AUTO_RENEWAL = "auto_renewal"
    NON_COMPETE = "non_compete"
    CONFIDENTIALITY_OVERREACH = "confidentiality_overreach"
    IP_ASSIGNMENT = "ip_assignment"
    DATA_RETENTION = "data_retention"
    UNILATERAL_AUDIT = "unilateral_audit"
    ASSIGNMENT_CONTROL = "assignment_control"
    CLASS_ACTION_WAIVER = "class_action_waiver"
    NOTICE_CURE = "notice_cure"
    HIDDEN_FEES = "hidden_fees"
    SAFE = "safe"


CATEGORIES = tuple(category.value for category in Category)
RISK_CATEGORIES = tuple(category.value for category in Category if category is not Category.SAFE)
LEGACY_CATEGORIES = (
    Category.UNILATERAL_TERMINATION.value,
    Category.UNILATERAL_AMENDMENT.value,
    Category.FORCED_ARBITRATION.value,
    Category.DATA_OWNERSHIP.value,
    Category.LIABILITY_PENALTY.value,
    Category.SAFE.value,
)

DISPLAY_NAMES = {
    Category.UNILATERAL_TERMINATION.value: "Unilateral termination / suspension",
    Category.UNILATERAL_AMENDMENT.value: "Unilateral terms change",
    Category.FORCED_ARBITRATION.value: "Forced arbitration / jurisdiction lock-in",
    Category.DATA_OWNERSHIP.value: "Broad data sharing / content ownership grab",
    Category.LIABILITY_PENALTY.value: "Liability cap / hidden penalty",
    Category.AUTO_RENEWAL.value: "Auto-renewal / cancellation friction",
    Category.NON_COMPETE.value: "Non-compete / restraint on work",
    Category.CONFIDENTIALITY_OVERREACH.value: "Confidentiality overreach",
    Category.IP_ASSIGNMENT.value: "IP / work-product assignment",
    Category.DATA_RETENTION.value: "Data retention / deletion gap",
    Category.UNILATERAL_AUDIT.value: "Unilateral audit / inspection right",
    Category.ASSIGNMENT_CONTROL.value: "Assignment / change-of-control",
    Category.CLASS_ACTION_WAIVER.value: "Class-action waiver",
    Category.NOTICE_CURE.value: "Notice-and-cure removal",
    Category.HIDDEN_FEES.value: "Hidden fees / surprise charges",
    Category.SAFE.value: "Safe or standard clause",
}

SHORT_NAMES = {
    Category.UNILATERAL_TERMINATION.value: "Termination",
    Category.UNILATERAL_AMENDMENT.value: "Terms change",
    Category.FORCED_ARBITRATION.value: "Arbitration",
    Category.DATA_OWNERSHIP.value: "Data grab",
    Category.LIABILITY_PENALTY.value: "Liability",
    Category.AUTO_RENEWAL.value: "Renewal",
    Category.NON_COMPETE.value: "Non-compete",
    Category.CONFIDENTIALITY_OVERREACH.value: "Confidentiality",
    Category.IP_ASSIGNMENT.value: "IP assignment",
    Category.DATA_RETENTION.value: "Data deletion",
    Category.UNILATERAL_AUDIT.value: "Audit rights",
    Category.ASSIGNMENT_CONTROL.value: "Assignment",
    Category.CLASS_ACTION_WAIVER.value: "Class waiver",
    Category.NOTICE_CURE.value: "Notice / cure",
    Category.HIDDEN_FEES.value: "Hidden fees",
    Category.SAFE.value: "Standard",
}

SEVERITY = {
    Category.UNILATERAL_TERMINATION.value: 0.82,
    Category.UNILATERAL_AMENDMENT.value: 0.86,
    Category.FORCED_ARBITRATION.value: 0.74,
    Category.DATA_OWNERSHIP.value: 0.91,
    Category.LIABILITY_PENALTY.value: 0.84,
    Category.AUTO_RENEWAL.value: 0.72,
    Category.NON_COMPETE.value: 0.88,
    Category.CONFIDENTIALITY_OVERREACH.value: 0.64,
    Category.IP_ASSIGNMENT.value: 0.86,
    Category.DATA_RETENTION.value: 0.79,
    Category.UNILATERAL_AUDIT.value: 0.66,
    Category.ASSIGNMENT_CONTROL.value: 0.68,
    Category.CLASS_ACTION_WAIVER.value: 0.76,
    Category.NOTICE_CURE.value: 0.70,
    Category.HIDDEN_FEES.value: 0.78,
    Category.SAFE.value: 0.08,
}

CATEGORY_ORDER = {category: index for index, category in enumerate(CATEGORIES)}

CATEGORY_GROUPS = {
    "Control": (
        Category.UNILATERAL_TERMINATION.value,
        Category.UNILATERAL_AMENDMENT.value,
        Category.UNILATERAL_AUDIT.value,
        Category.ASSIGNMENT_CONTROL.value,
        Category.NOTICE_CURE.value,
    ),
    "Money": (
        Category.LIABILITY_PENALTY.value,
        Category.AUTO_RENEWAL.value,
        Category.HIDDEN_FEES.value,
    ),
    "Data and IP": (
        Category.DATA_OWNERSHIP.value,
        Category.DATA_RETENTION.value,
        Category.CONFIDENTIALITY_OVERREACH.value,
        Category.IP_ASSIGNMENT.value,
    ),
    "Disputes and work": (
        Category.FORCED_ARBITRATION.value,
        Category.CLASS_ACTION_WAIVER.value,
        Category.NON_COMPETE.value,
    ),
}
