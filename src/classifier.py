import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib

from .context import AuditContext
from .labels import CATEGORIES, Category, CATEGORY_ORDER
from .schema import Clause, ClauseResult, TriggerSpan


@dataclass(frozen=True)
class Rule:
    category: str
    pattern: str
    reason: str
    weight: float = 1.0
    review_only: bool = False


RULES = (
    Rule(
        Category.UNILATERAL_TERMINATION.value,
        r"(?:reserve(?:s|d)?\s+the\s+right\s+to|may|can)\s+(?:immediately\s+)?(?:terminate|suspend|close|disable|block|freeze|forfeit)[^.;]{0,160}?(?:without\s+(?:prior\s+|advance\s+)?notice|at\s+(?:its|our|the\s+company'?s?)\s+sole\s+discretion|for\s+any\s+reason|at\s+any\s+time|immediately)",
        "The provider can end or restrict access on its own terms.",
        1.8,
    ),
    Rule(
        Category.UNILATERAL_TERMINATION.value,
        r"(?:at|in)\s+(?:its|our|the\s+company'?s?)\s+(?:sole|absolute|unlimited)\s+discretion[^.;]{0,160}?(?:terminat|suspend|remov|delet|forfeit|refus)",
        "The decision to cut off access is left entirely to the provider.",
        1.7,
    ),
    Rule(
        Category.UNILATERAL_TERMINATION.value,
        r"(?:terminat|suspend|forfeit)[^.;]{0,140}?(?:without\s+(?:prior\s+|advance\s+)?notice|without\s+(?:any\s+)?(?:refund|compensation|liability)|no\s+(?:refund|compensation|notice))",
        "The clause removes advance warning or payment when access ends.",
        1.6,
    ),
    Rule(
        Category.UNILATERAL_TERMINATION.value,
        r"immediately\s+terminate[^.;]{0,120}?(?:account|agreement|service|access|employment)",
        "Termination can take effect at once.",
        1.3,
    ),
    Rule(
        Category.UNILATERAL_AMENDMENT.value,
        r"(?:reserve(?:s|d)?\s+the\s+right\s+to|may|can)\s+(?:modify|change|amend|update|revise|alter)[^.;]{0,180}?(?:at\s+any\s+time|without\s+(?:prior\s+|advance\s+)?notice|sole\s+discretion|effective\s+immediately)",
        "The provider can rewrite the agreement after you have accepted it.",
        1.8,
    ),
    Rule(
        Category.UNILATERAL_AMENDMENT.value,
        r"(?:changes?|updates?|modifications?)[^.;]{0,120}?(?:these|this)\s+(?:terms|policy|agreement|conditions)[^.;]{0,120}?(?:effective\s+immediately|without\s+(?:prior\s+)?notice|posting|sole\s+discretion)",
        "A policy change can become binding with little or no direct notice.",
        1.5,
    ),
    Rule(
        Category.UNILATERAL_AMENDMENT.value,
        r"continued\s+use[^.;]{0,140}?(?:constitutes?|shall\s+constitute|deemed|means)[^.;]{0,80}?(?:accept|agree|consent)",
        "Silent continued use is treated as agreement to new terms.",
        1.6,
    ),
    Rule(
        Category.FORCED_ARBITRATION.value,
        r"binding\s+arbitration",
        "Disputes must go through arbitration instead of ordinary court proceedings.",
        1.9,
    ),
    Rule(
        Category.FORCED_ARBITRATION.value,
        r"(?:arbitration|arbitrate)[^.;]{0,160}?(?:rather\s+than|instead\s+of|in\s+lieu\s+of)[^.;]{0,80}?(?:court|litigation|jury)",
        "The clause channels disputes away from court.",
        1.7,
    ),
    Rule(
        Category.FORCED_ARBITRATION.value,
        r"(?:exclusive|sole|only)\s+(?:jurisdiction|venue|forum)[^.;]{0,140}?(?:court|tribunal|located|state|country)",
        "The forum for disputes is fixed in one location.",
        1.4,
    ),
    Rule(
        Category.DATA_OWNERSHIP.value,
        r"(?:irrevocable|perpetual|worldwide|royalty[- ]free)[^.;]{0,120}?licen[sc]e",
        "The license may continue beyond the relationship or without payment.",
        1.9,
    ),
    Rule(
        Category.DATA_OWNERSHIP.value,
        r"(?:grant|license)[^.;]{0,140}?(?:company|we|provider)[^.;]{0,140}?(?:use|reproduce|distribute|modify|publish)[^.;]{0,120}?(?:content|material|work|data|upload)",
        "Your material can be used broadly by the provider.",
        1.5,
    ),
    Rule(
        Category.DATA_OWNERSHIP.value,
        r"(?:share|disclose|sell|transfer)[^.;]{0,160}?(?:personal\s+(?:data|information)|your\s+(?:data|information|content))[^.;]{0,160}?(?:third\s+part|affiliate|partner|advertiser|broker)",
        "Your information may reach other organizations.",
        1.8,
    ),
    Rule(
        Category.DATA_OWNERSHIP.value,
        r"(?:you\s+(?:hereby\s+)?assign[^.;]{0,160}?(?:content|material|submission|data)|transfer\s+all\s+(?:right|ownership)[^.;]{0,120}?(?:content|data|material)|we\s+(?:own|retain)[^.;]{0,80}?(?:your|user)\s+(?:content|submission))",
        "Ownership or control of your work is shifted to the provider.",
        1.9,
    ),
    Rule(
        Category.LIABILITY_PENALTY.value,
        r"in\s+no\s+event[^.;]{0,220}?(?:liable|liability|damages)",
        "The provider tries to rule out responsibility for harm.",
        1.9,
    ),
    Rule(
        Category.LIABILITY_PENALTY.value,
        r"(?:liability|damages)[^.;]{0,140}?(?:limited|cap(?:ped)?)[^.;]{0,100}?(?:fees\s+paid|amount\s+paid|subscription|\$\s?\d+|\d+\s+(?:rupees|inr|dollars))",
        "Any recovery is capped at a small amount.",
        1.7,
    ),
    Rule(
        Category.LIABILITY_PENALTY.value,
        r"(?:exclude|disclaim)[^.;]{0,140}?(?:all\s+)?warrant(?:y|ies)|as\s+is[^.;]{0,80}?(?:without\s+warrant|all\s+fault)",
        "Quality or fitness promises are removed.",
        1.3,
    ),
    Rule(
        Category.LIABILITY_PENALTY.value,
        r"(?:indemnify|hold\s+harmless)[^.;]{0,180}?(?:any\s+and\s+all|all\s+claims|losses|damages|costs)",
        "You may have to cover the provider's losses and legal costs.",
        1.7,
    ),
    Rule(
        Category.LIABILITY_PENALTY.value,
        r"(?:liquidated\s+damages|penalty\s+of)",
        "An extra charge or forfeiture is built into the deal.",
        1.5,
    ),
    Rule(
        Category.LIABILITY_PENALTY.value,
        r"interest[^.;]{0,80}?(?:at|of)\s+(?:the\s+)?\d+(?:\.\d+)?\s?%[^.;]{0,60}?(?:per\s+(?:month|annum|year)|monthly|daily)",
        "A high or compounding interest rate may apply.",
        1.2,
    ),
    Rule(
        Category.AUTO_RENEWAL.value,
        r"(?:auto(?:matic(?:ally)?)?\s+renew|renewed\s+for\s+successive|automatically\s+extend)[^.;]{0,180}?(?:unless|without|notice|charge|fee)",
        "The agreement can roll over before you notice.",
        1.4,
    ),
    Rule(
        Category.AUTO_RENEWAL.value,
        r"(?:renewal|renewed)[^.;]{0,140}?(?:unless|requires?)[^.;]{0,100}?(?:notice|cancel|written)",
        "Renewal depends on a notice step that is easy to miss.",
        1.2,
    ),
    Rule(
        Category.NON_COMPETE.value,
        r"(?:shall\s+not|will\s+not|agrees?\s+not\s+to|restricted\s+from)[^.;]{0,160}?(?:engage|work|employment|compete|carry\s+on\s+business)[^.;]{0,160}?(?:during|after|for\s+\w+\s+(?:months|years)|without\s+written\s+consent)",
        "Future work or employment is restricted.",
        1.7,
    ),
    Rule(
        Category.NON_COMPETE.value,
        r"\bnon[- ]compete\b|\brestraint\s+of\s+trade\b",
        "A non-compete restraint is stated directly.",
        1.6,
    ),
    Rule(
        Category.CONFIDENTIALITY_OVERREACH.value,
        r"confidential[^.;]{0,180}?(?:forever|perpetual|indefinite|any\s+purpose|without\s+limit|including\s+after\s+termination)",
        "The confidentiality duty has no clear limit or endpoint.",
        1.3,
    ),
    Rule(
        Category.CONFIDENTIALITY_OVERREACH.value,
        r"(?:shall\s+not|may\s+not)[^.;]{0,120}?disclose[^.;]{0,140}?(?:even\s+to|including|lawyer|court|regulator)",
        "Even lawful or necessary disclosures may be blocked.",
        1.5,
    ),
    Rule(
        Category.IP_ASSIGNMENT.value,
        r"(?:hereby\s+)?assign[^.;]{0,160}?(?:all|any)[^.;]{0,140}?(?:work\s+product|inventions?|ideas?|code|designs?|reports?|materials?)",
        "Ownership of created work is transferred.",
        1.8,
    ),
    Rule(
        Category.IP_ASSIGNMENT.value,
        r"(?:we|company)\s+(?:own|retain)[^.;]{0,120}?(?:your|user)?\s*(?:work\s+product|submissions?|materials?)",
        "The other party claims ownership or control of your work.",
        1.6,
    ),
    Rule(
        Category.DATA_RETENTION.value,
        r"(?:retain|keep|store)[^.;]{0,180}?(?:personal\s+data|personal\s+information|your\s+data)[^.;]{0,180}?(?:indefinitely|as\s+long\s+as|any\s+purpose|even\s+after\s+(?:termination|closure|deletion))",
        "Personal data may be kept without a clear end date.",
        1.6,
    ),
    Rule(
        Category.DATA_RETENTION.value,
        r"(?:no|without)[^.;]{0,120}?(?:deletion|delete|retention\s+period|data\s+removal)",
        "There is no clear deletion or retention limit.",
        1.3,
    ),
    Rule(
        Category.UNILATERAL_AUDIT.value,
        r"(?:may|can|reserve[^.;]{0,60}right\s+to)[^.;]{0,120}?(?:enter|inspect|audit|examine)[^.;]{0,180}?(?:without\s+(?:prior\s+)?notice|at\s+any\s+time|sole\s+discretion)",
        "Inspection or entry can happen without meaningful limits.",
        1.6,
    ),
    Rule(
        Category.ASSIGNMENT_CONTROL.value,
        r"(?:may|can|reserve[^.;]{0,60}right\s+to)[^.;]{0,120}?(?:assign|transfer|novate)[^.;]{0,180}?(?:without\s+(?:your\s+)?consent|at\s+any\s+time|sole\s+discretion)",
        "The agreement can be moved to another party without your consent.",
        1.5,
    ),
    Rule(
        Category.CLASS_ACTION_WAIVER.value,
        r"waiv(?:e|er|ing)[^.;]{0,140}?class\s+action",
        "A collective claim right is given up in advance.",
        1.7,
    ),
    Rule(
        Category.NOTICE_CURE.value,
        r"(?:without|no)[^.;]{0,120}?(?:notice|opportunity\s+to\s+cure|chance\s+to\s+fix|cure\s+period)",
        "Notice or a chance to fix the problem is removed.",
        1.4,
    ),
    Rule(
        Category.HIDDEN_FEES.value,
        r"(?:hidden|additional|collection)\s+(?:fee|charge|cost)|(?:non[- ]refundable|processing\s+fee|convenience\s+fee|early\s+termination\s+fee)|fee[^.;]{0,120}?(?:not\s+disclosed|may\s+change|additional)",
        "A charge may appear without being clear upfront.",
        1.4,
    ),
)

MULTILINGUAL_RULES = (
    Rule(
        Category.UNILATERAL_TERMINATION.value,
        r"एकतरफा|बिना\s+(?:पूर्व\s+)?सूचना|अपने\s+(?:विवेक|विवेकाधीन)\s+से\s+समाप्त",
        "Hindi wording allows one-sided termination or no prior notice.",
        1.5,
    ),
    Rule(
        Category.UNILATERAL_AMENDMENT.value,
        r"बिना\s+सूचना\s+(?:बदल|संशोधित)|किसी\s+भी\s+समय\s+बदल",
        "Hindi wording allows changes without notice or at any time.",
        1.5,
    ),
    Rule(
        Category.FORCED_ARBITRATION.value,
        r"बाध्य\s+मध्यस्थता|निर्णायक\s+मध्यस्थता|मध्यस्थता[^.;]{0,80}?अदालत",
        "Hindi wording points to mandatory arbitration.",
        1.6,
    ),
    Rule(
        Category.DATA_OWNERSHIP.value,
        r"डेटा\s+साझा|व्यक्तिगत\s+डेटा|सामग्री\s+का\s+उपयोग",
        "Hindi wording describes broad data or content rights.",
        1.3,
    ),
    Rule(
        Category.LIABILITY_PENALTY.value,
        r"क्षतिपूर्ति\s+सीमा|कोई\s+दायित्व\s+नहीं|गैर-वापसी\s+योग्य",
        "Hindi wording limits liability or creates a forfeiture.",
        1.4,
    ),
    Rule(
        Category.AUTO_RENEWAL.value,
        r"स्वतः\s+नवीनीकृत|स्वचालित\s+नवीनीकरण",
        "Hindi wording describes automatic renewal.",
        1.4,
    ),
    Rule(
        Category.HIDDEN_FEES.value,
        r"अतिरिक्त\s+शुल्क|प्रक्रिया\s+शुल्क|अतिरिक्त\s+भुगतान",
        "Hindi wording describes an extra charge.",
        1.3,
    ),
)

BROAD_RULES = (
    Rule(
        Category.FORCED_ARBITRATION.value,
        r"\barbitrat(?:ion|or|ors)\b|referred\s+to\s+the\s+arbitrator",
        "Arbitration is mentioned; check whether it is binding and one-sided.",
        0.9,
        True,
    ),
    Rule(
        Category.DATA_OWNERSHIP.value,
        r"\birrevocable\b|\bperpetual\b|\bworldwide\b",
        "Irrevocable or continuing rights are mentioned; check what cannot be undone.",
        0.9,
        True,
    ),
    Rule(
        Category.LIABILITY_PENALTY.value,
        r"\bindemnif(?:y|ication|ied)\b|keep\s+harmless",
        "Costs or claims may be shifted; check who is protected.",
        0.95,
        True,
    ),
    Rule(
        Category.LIABILITY_PENALTY.value,
        r"\bliability\b|\bdamages\b|\bpenalt(?:y|ies)\b",
        "Liability or damages are discussed; check for caps or exclusions.",
        0.65,
        True,
    ),
    Rule(
        Category.UNILATERAL_TERMINATION.value,
        r"\bterminat(?:e|ion|ed)\b|\bsuspend(?:ed|sion)?\b",
        "Ending or suspension is discussed; check notice and symmetry.",
        0.65,
        True,
    ),
    Rule(
        Category.UNILATERAL_AMENDMENT.value,
        r"\bamend(?:ment|ments|ed)?\b|\bmodif(?:y|ication|ications|ied)\b",
        "Changes are discussed; check who can make them and whether notice is required.",
        0.65,
        True,
    ),
    Rule(
        Category.DATA_OWNERSHIP.value,
        r"\bshare\b|\bdisclose\b",
        "Sharing or transfer is mentioned; check what information or rights move.",
        0.55,
        True,
    ),
    Rule(
        Category.AUTO_RENEWAL.value,
        r"\brenew(?:al|ed|s)?\b|\brollover\b",
        "Renewal is mentioned; check the cancellation window.",
        0.6,
        True,
    ),
    Rule(
        Category.NON_COMPETE.value,
        r"\bnon[- ]?compete\b|restraint\s+of\s+trade",
        "A work restriction is mentioned; check scope and duration.",
        0.8,
        True,
    ),
    Rule(
        Category.CONFIDENTIALITY_OVERREACH.value,
        r"\bconfidential(?:ity)?\b|\bsecrecy\b",
        "Confidentiality is mentioned; check exceptions and duration.",
        0.55,
        True,
    ),
    Rule(
        Category.IP_ASSIGNMENT.value,
        r"\bassign(?:ment|ed)?\b|work\s+product|intellectual\s+property",
        "Ownership or licensing is mentioned; check what transfers.",
        0.7,
        True,
    ),
    Rule(
        Category.DATA_RETENTION.value,
        r"\bretention\b|\bretain\b|\bdelete\b|\bdeletion\b",
        "Data handling is mentioned; check retention and deletion duties.",
        0.6,
        True,
    ),
    Rule(
        Category.UNILATERAL_AUDIT.value,
        r"\baudit\b|\binspect(?:ion)?\b|\bentry\b",
        "Inspection or entry is mentioned; check notice and limits.",
        0.6,
        True,
    ),
    Rule(
        Category.ASSIGNMENT_CONTROL.value,
        r"\bassign(?:ment)?\b|\btransfer\b|\bnovat(?:e|ion)\b",
        "Transfer or control change is mentioned; check consent requirements.",
        0.6,
        True,
    ),
    Rule(
        Category.CLASS_ACTION_WAIVER.value,
        r"\bclass\s+action\b|\bcollective\s+claim\b",
        "Collective claims are mentioned; check whether rights are waived.",
        0.75,
        True,
    ),
    Rule(
        Category.NOTICE_CURE.value,
        r"\bnotice\b|\bcure\b",
        "Notice or cure is mentioned; check whether the protection is removed.",
        0.5,
        True,
    ),
    Rule(
        Category.HIDDEN_FEES.value,
        r"\bfee\b|\bcharge\b|\bcost\b",
        "A charge is mentioned; check disclosure and refund terms.",
        0.5,
        True,
    ),
)


def _compile(rules: tuple[Rule, ...]) -> tuple[tuple[Rule, re.Pattern[str]], ...]:
    return tuple((rule, re.compile(rule.pattern, re.IGNORECASE)) for rule in rules)


COMPILED_RULES = _compile(RULES)
COMPILED_BROAD_RULES = _compile(BROAD_RULES)
COMPILED_MULTILINGUAL_RULES = _compile(MULTILINGUAL_RULES)


class PredatoryClauseClassifier:
    def __init__(
        self,
        engine: str = "auto",
        baseline_path: str | None = None,
        transformer_path: str | None = None,
        broad: bool = False,
        language: str = "English",
        context: AuditContext | dict | None = None,
    ):
        self.engine = engine
        self.baseline_path = baseline_path
        self.transformer_path = transformer_path
        self.broad = broad
        self.context = AuditContext.from_dict(context)
        self.language = language
        self.baseline = None
        self.vectorizer = None
        self.transformer = None
        self.label_names: list[str] = list(CATEGORIES)
        if engine in {"auto", "baseline"} and baseline_path and Path(baseline_path).exists():
            artifact = joblib.load(baseline_path)
            self.baseline = artifact["model"]
            self.vectorizer = artifact["vectorizer"]
            self.label_names = list(artifact.get("labels", CATEGORIES))
        if engine in {"auto", "transformer"} and transformer_path and Path(transformer_path).exists():
            try:
                from .explain import TransformerExplainer

                self.transformer = TransformerExplainer(transformer_path)
                self.label_names = self.transformer.labels
            except Exception:
                self.transformer = None

    @property
    def active_engine(self) -> str:
        if self.engine == "transformer" and self.transformer is not None:
            base = "legal-bert"
        elif self.engine == "baseline" and self.baseline is not None:
            base = "tfidf-logreg"
        elif self.engine == "auto":
            if self.transformer is not None:
                base = "legal-bert"
            elif self.baseline is not None:
                base = "tfidf-logreg"
            else:
                base = "rules"
        else:
            base = "rules"
        return f"{base}+review" if self.broad else base

    def _active_rules(self) -> tuple[tuple[Rule, re.Pattern[str]], ...]:
        rules = COMPILED_RULES
        if self.language.lower() in {"hindi", "hinglish"}:
            rules += COMPILED_MULTILINGUAL_RULES
        if self.broad:
            rules += COMPILED_BROAD_RULES
        return rules

    def rule_prediction(self, text: str) -> dict[str, Any]:
        scores = {category: 0.0 for category in CATEGORIES}
        triggers: list[TriggerSpan] = []
        strong_categories: set[str] = set()
        broad_categories: set[str] = set()
        reasons: list[str] = []
        for rule, pattern in self._active_rules():
            for match in pattern.finditer(text):
                phrase = match.group(0).strip()
                scores[rule.category] += rule.weight
                triggers.append(
                    TriggerSpan(
                        text=phrase,
                        start=match.start(),
                        end=match.end(),
                        category=rule.category,
                        weight=rule.weight,
                        reason=rule.reason,
                    )
                )
                if rule.review_only:
                    broad_categories.add(rule.category)
                else:
                    strong_categories.add(rule.category)
        best = max(CATEGORY_ORDER, key=lambda category: (scores[category], -CATEGORY_ORDER[category]))
        if scores[best] <= 0:
            return {
                "category": Category.SAFE.value,
                "confidence": 0.78,
                "triggers": [],
                "scores": scores,
                "review_required": False,
                "review_reasons": [],
            }
        confidence = min(0.98, 0.52 + 0.11 * scores[best] + 0.025 * len(triggers))
        total = sum(scores.values()) or 1.0
        probabilities = {category: scores[category] / total for category in CATEGORIES}
        probabilities[Category.SAFE.value] = max(0.02, 1 - confidence)
        review_required = False
        if best in broad_categories and best not in strong_categories:
            review_required = True
            reasons.append("Only broad review wording matched this category.")
        if confidence < self.context.review_threshold():
            review_required = True
            reasons.append("Rule confidence is below the selected review threshold.")
        return {
            "category": best,
            "confidence": confidence,
            "triggers": triggers,
            "scores": scores,
            "probabilities": probabilities,
            "review_required": review_required,
            "review_reasons": reasons,
        }

    def model_prediction(self, text: str) -> tuple[str, float, dict[str, float]] | None:
        if self.transformer is not None:
            return self.transformer.predict(text)
        if self.baseline is not None and self.vectorizer is not None:
            features = self.vectorizer.transform([text])
            probabilities = self.baseline.predict_proba(features)[0]
            pairs = sorted(
                ((self.label_names[index], float(value)) for index, value in enumerate(probabilities)),
                key=lambda item: item[1],
                reverse=True,
            )
            return pairs[0][0], pairs[0][1], dict(pairs)
        return None

    def predict(self, clause_text: str) -> dict[str, Any]:
        rules = self.rule_prediction(clause_text)
        rule_category = rules["category"]
        rule_confidence = rules["confidence"]
        category = rule_category
        confidence = rule_confidence
        secondary = None
        probabilities = rules.get("probabilities", rules["scores"])
        review_required = bool(rules["review_required"])
        review_reasons = list(rules["review_reasons"])
        model_prediction = self.model_prediction(clause_text) if self.engine != "rules" else None
        if model_prediction:
            model_category, model_confidence, model_probabilities = model_prediction
            if rule_category == Category.SAFE.value:
                category, confidence = model_category, model_confidence
            elif model_category != rule_category:
                if rule_confidence >= 0.78 and sum(rules["scores"].values()) >= 1.4:
                    category, confidence = rule_category, min(0.94, rule_confidence)
                    secondary = (model_category, model_confidence)
                elif model_confidence >= 0.72:
                    category, confidence = model_category, model_confidence
                    secondary = (rule_category, rule_confidence)
                review_required = True
                review_reasons.append("Rules and model disagree; human review is recommended.")
            else:
                confidence = max(rule_confidence, model_confidence)
            probabilities = model_probabilities or probabilities
            if confidence < self.context.review_threshold():
                review_required = True
                review_reasons.append("Model confidence is below the selected review threshold.")
        return {
            "category": category,
            "confidence": round(float(confidence), 4),
            "triggers": rules["triggers"],
            "probabilities": probabilities,
            "secondary": secondary,
            "engine": self.active_engine,
            "review_required": review_required,
            "review_reasons": review_reasons,
        }

    def predict_clause(self, clause: Clause) -> ClauseResult:
        from .risk import assess_clause

        return assess_clause(clause, self.predict(clause.text), self.context)
