from .labels import Category
from .schema import TriggerSpan


WARNINGS = {
    Category.UNILATERAL_TERMINATION.value: (
        "This clause lets the other party end, suspend, or restrict access using its own judgment.",
        "The trigger wording {quotes} is the part that creates that risk.",
    ),
    Category.UNILATERAL_AMENDMENT.value: (
        "This clause allows the other party to change the agreement after you have already accepted it.",
        "The trigger wording {quotes} is the part that allows a silent or one-sided update.",
    ),
    Category.FORCED_ARBITRATION.value: (
        "This clause limits how and where you can challenge a dispute with the other party.",
        "The trigger wording {quotes} is the part that locks in that process or location.",
    ),
    Category.DATA_OWNERSHIP.value: (
        "This clause gives the other party broad rights over your content, data, or information.",
        "The trigger wording {quotes} is the part that creates that broad right.",
    ),
    Category.LIABILITY_PENALTY.value: (
        "This clause limits what you can recover or adds a cost, forfeiture, or automatic renewal.",
        "The trigger wording {quotes} is the part that creates that financial exposure.",
    ),
    Category.AUTO_RENEWAL.value: (
        "This clause can keep the agreement alive after you stop actively using or paying attention to it.",
        "The trigger wording {quotes} is the part that creates the rollover or cancellation burden.",
    ),
    Category.NON_COMPETE.value: (
        "This clause restricts where, when, or for whom you may work after the relationship ends.",
        "The trigger wording {quotes} is the part that creates that restraint on future work.",
    ),
    Category.CONFIDENTIALITY_OVERREACH.value: (
        "This clause may stop you from speaking about ordinary facts, disputes, or lawful disclosures.",
        "The trigger wording {quotes} is the part that makes the confidentiality duty unusually broad.",
    ),
    Category.IP_ASSIGNMENT.value: (
        "This clause shifts ownership of work, ideas, or materials you create to the other party.",
        "The trigger wording {quotes} is the part that transfers or licenses that work.",
    ),
    Category.DATA_RETENTION.value: (
        "This clause allows personal data to be kept or reused without a clear deletion or retention limit.",
        "The trigger wording {quotes} is the part that creates the open-ended data practice.",
    ),
    Category.UNILATERAL_AUDIT.value: (
        "This clause lets the other party inspect, enter, or review your premises, records, or systems on its own terms.",
        "The trigger wording {quotes} is the part that creates that one-sided access right.",
    ),
    Category.ASSIGNMENT_CONTROL.value: (
        "This clause lets the other party transfer the agreement or change control without your agreement.",
        "The trigger wording {quotes} is the part that allows that transfer or control change.",
    ),
    Category.CLASS_ACTION_WAIVER.value: (
        "This clause gives up your ability to join with other affected people in a collective claim.",
        "The trigger wording {quotes} is the part that waives the collective forum.",
    ),
    Category.NOTICE_CURE.value: (
        "This clause reduces or removes the notice and chance to fix a problem before consequences apply.",
        "The trigger wording {quotes} is the part that weakens the notice-and-cure protection.",
    ),
    Category.HIDDEN_FEES.value: (
        "This clause can create charges or forfeitures that are easy to miss before you commit.",
        "The trigger wording {quotes} is the part that creates the surprise charge or loss.",
    ),
}


def quote_triggers(triggers: list[TriggerSpan], limit: int = 2) -> str:
    phrases = []
    for trigger in triggers[:limit]:
        phrase = " ".join(trigger.text.split())
        if phrase:
            phrases.append(f'"{phrase}"')
    if not phrases:
        return "in the full clause"
    return "; ".join(phrases)


def plain_english_warning(category: str, clause_text: str, triggers: list[TriggerSpan]) -> str:
    if category == Category.SAFE.value:
        return (
            "No high-risk trigger phrase was found in this clause by the active screening engine."
            " Treat this as a screening result, not legal advice, and read the surrounding terms as well."
        )
    first, second = WARNINGS.get(
        category,
        (
            "This clause was flagged as potentially risky by the screening engine.",
            "The trigger wording {quotes} is the part that should be reviewed closely.",
        ),
    )
    return f"{first} {second.format(quotes=quote_triggers(triggers))}"
