"""Turning the model's reply into a Verdict, or refusing to.

The contract is strict JSON (CLASSIFIER.md section 2). Anything that does not meet it raises
UnusableOutput with a short reason; the check turns that into fail open and records the
reason. Checks that need the message itself (is the span really in it, is the line in the set,
does its route match the target) happen once, for every backend, in app/domain/check.py.
"""

import json
import re

from app.classifier.base import Route, Verdict

_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


class UnusableOutput(Exception):
    """The model answered, but not with something we can act on."""

    def __init__(self, reason: str, prompt_tokens: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.prompt_tokens = prompt_tokens


def parse_verdict(content: str | None) -> Verdict:
    raw = (content or "").strip()
    fenced = _FENCE.match(raw)
    if fenced:  # The prompt forbids fences, but models add them anyway.
        raw = fenced.group(1)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # Models sometimes reason out loud before the JSON despite being told not to. Take the
        # last complete object in the reply; every other check below still applies. A reply
        # cut off before its object closed stays unparseable and fails open.
        data = _last_object(raw)
        if data is None:
            raise UnusableOutput("unparseable") from None
    if not isinstance(data, dict):
        raise UnusableOutput("unparseable")

    fallacious = data.get("fallacious")
    if not isinstance(fallacious, bool):
        raise UnusableOutput("bad_fallacious")
    if not fallacious:
        return Verdict.clean()

    try:
        route = Route(data.get("target"))
    except ValueError:
        raise UnusableOutput("bad_target") from None

    confidence = data.get("confidence")
    # bool is an int in Python; a true/false confidence is not a number.
    if isinstance(confidence, bool) or not isinstance(confidence, int | float):
        raise UnusableOutput("bad_confidence")

    span, line_id, move = data.get("span"), data.get("line_id"), data.get("type")
    if not isinstance(span, str):
        raise UnusableOutput("span_not_in_text")
    if not isinstance(line_id, str):
        raise UnusableOutput("unknown_line")
    move = move.strip().lower() if isinstance(move, str) else None
    if move and "straw" in move:
        # Never reintroduce straw man (CLASSIFIER.md section 1), even if the model does.
        raise UnusableOutput("straw_man")

    return Verdict(
        flagged=True,
        route=route,
        move=move,
        span=span,
        confidence=float(confidence),
        line_id=line_id,
    )


def _last_object(text: str) -> dict | None:
    decoder = json.JSONDecoder()
    found = None
    for start in (i for i, ch in enumerate(text) if ch == "{"):
        try:
            value, _ = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and "fallacious" in value:
            found = value
    return found
