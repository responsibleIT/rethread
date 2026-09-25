"""Crude pattern matching over arbitrary input. For building the send path and the card.

Each rule is a regex, the move it stands for, the route that move belongs on, a fixed
confidence and the copy line to show. Some confidences sit below the default threshold on
purpose, so the suppression path gets exercised too.
"""

import re
from dataclasses import dataclass

from app.classifier.base import Route, Thread, Verdict


@dataclass(frozen=True)
class Rule:
    pattern: re.Pattern[str]
    move: str
    route: Route
    confidence: float
    line_id: str


def _rule(pattern: str, move: str, route: Route, confidence: float, line_id: str) -> Rule:
    return Rule(re.compile(pattern, re.IGNORECASE), move, route, confidence, line_id)


P, A = Route.PERSON, Route.ARGUMENT
PERSON = "person_about_person"

RULES: list[Rule] = [
    # Aimed at the person.
    _rule(
        r"\byou(?:'re| are) (?:an? )?(?:idiot|stupid|clueless|naive|ignorant)\b",
        "ad_hominem",
        P,
        0.92,
        PERSON,
    ),
    _rule(r"\b(?:idiots?|morons?|clowns?)\b", "ridicule", P, 0.85, PERSON),
    _rule(r"\byou(?: would| of all people)\b|\bcoming from you\b", "tu_quoque", P, 0.80, PERSON),
    _rule(r"\bhypocrit(?:e|ical)\b", "tu_quoque", P, 0.82, PERSON),
    _rule(r"\bpeople like (?:you|them)\b", "guilt_by_association", P, 0.83, PERSON),
    _rule(r"\bof course (?:you|they) (?:would|think)\b", "poisoning_the_well", P, 0.78, PERSON),
    _rule(r"\blol\b|\bseriously\?", "contempt", P, 0.60, PERSON),
    # Aimed at the argument.
    _rule(
        r"^(?:all|every|no) \w+(?: \w+)? (?:are|is|do|does|never|always|can'?t|don'?t)\b",
        "unsupported_claim",
        A,
        0.82,
        "arg_unsupported",
    ),
    _rule(
        r"\b(?:always been done|it'?s tradition|the way it'?s always)\b",
        "appeal_to_tradition",
        A,  # Argument side since prompt v3.
        0.77,
        "arg_doing_the_work",
    ),
    _rule(
        r"\beither\b.{1,80}\bor\b|\bor you\b.{1,80}\bor you\b|\bonly two (?:options|choices)\b",
        "false_dilemma",
        A,
        0.86,
        "arg_only_options",
    ),
    _rule(
        r"\b(?:everyone|nobody|all of them) (?:knows|agrees|does)\b|\bi know someone who\b",
        "hasty_generalisation",
        A,
        0.79,
        "arg_one_case",
    ),
    _rule(
        r"\b(?:next thing|before you know it|where does it end|slippery slope)\b",
        "slippery_slope",
        A,
        0.84,
        "arg_every_step",
    ),
    _rule(
        r"\bwill (?:destroy|ruin|end) (?:us|everything|society)\b",
        "appeal_to_fear",
        A,
        0.81,
        "arg_every_step",
    ),
    _rule(
        r"\bever since\b.{1,80}\b(?:so|which is why)\b",
        "false_cause",
        A,
        0.76,
        "arg_doing_the_work",
    ),
    _rule(r"\bbecause of (?:that|this)\b", "false_cause", A, 0.55, "arg_doing_the_work"),
]


class RuleBasedClassifier:
    name = "rule_based"
    model = "regex-v1"
    prompt_hash = None

    async def check(self, text: str, thread: Thread | None = None) -> Verdict:
        # Context is ignored: patterns only ever look at the message itself.
        best: tuple[Rule, re.Match[str]] | None = None
        for rule in RULES:
            match = rule.pattern.search(text)
            if match and (best is None or rule.confidence > best[0].confidence):
                best = (rule, match)
        if best is None:
            return Verdict.clean()
        rule, match = best
        return Verdict(
            flagged=True,
            route=rule.route,
            move=rule.move,
            span=match.group(0),
            confidence=rule.confidence,
            line_id=rule.line_id,
        )
