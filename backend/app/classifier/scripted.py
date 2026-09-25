"""Flags only on planted phrases. Deterministic. For rehearsals and demos.

A facilitator can plant these in a rehearsal script and know exactly which card appears.
"""

from app.classifier.base import Route, Thread, Verdict

PLANTED: dict[str, Verdict] = {
    "you clearly haven't thought about this": Verdict(
        True,
        Route.PERSON,
        "ad_hominem",
        "you clearly haven't thought about this",
        0.90,
        "person_about_person",
    ),
    "either we ban it or we lose everything": Verdict(
        True,
        Route.ARGUMENT,
        "false_dilemma",
        "either we ban it or we lose everything",
        0.88,
        "arg_only_options",
    ),
    "my neighbour tried it once": Verdict(
        True,
        Route.ARGUMENT,
        "hasty_generalisation",
        "my neighbour tried it once",
        0.80,
        "arg_one_case",
    ),
    "and then where does it stop": Verdict(
        True,
        Route.ARGUMENT,
        "slippery_slope",
        "and then where does it stop",
        0.60,
        "arg_every_step",
    ),
}


class ScriptedClassifier:
    name = "scripted"
    model = "planted-v1"
    prompt_hash = None

    async def check(self, text: str, thread: Thread | None = None) -> Verdict:
        # Context is ignored: patterns only ever look at the message itself.
        lowered = text.lower()
        for phrase, verdict in PLANTED.items():
            start = lowered.find(phrase)
            if start >= 0:
                # Return the author's own casing, so the span check holds.
                span = text[start : start + len(phrase)]
                return Verdict(
                    True, verdict.route, verdict.move, span, verdict.confidence, verdict.line_id
                )
        return Verdict.clean()
