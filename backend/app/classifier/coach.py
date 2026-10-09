"""Arm B's writer: a plain-language explanation and a suggested rewrite for a shown card.

It runs only after the classifier's verdict is final and a card will be shown in an Arm B
room, so both arms get identical verdicts; the arms differ in the card layer only. What it
writes is shown to the author and then discarded: it is never stored and never logged.

The writer must never make a demeaning message more persuasive, and never add support the
author did not give (prompts/coach_v2.txt). A rewrite is offered only where an honest one
exists; the check below withholds any suggestion that brings in evidence language the author
never used, whatever the prompt said.
"""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import litellm
from pydantic import SecretStr

from app.classifier.base import Route, Thread, Verdict
from app.classifier.copy_set import UNSUPPORTED
from app.classifier.parse import UnusableOutput, last_object

# v2: an ethics section (no euphemisms for demeaning messages, may offer no rewrite) and no
# added support on any route.
# v3: who said what. The author's own lines are marked, and the writer may not answer them as
# if someone else had said them, or invent anyone's position.
# v4: the explanation as the author's own first-person thought. Tried on 2026-09-26 and
# reverted the same day: it read strangely.
# v5: v3 plus judging the rewrite as a whole (what remains after the fix must not itself be a
# hostile or sweeping judgement), with countries, peoples, governments and institutions named.
COACH_VERSION = "coach_v5"
COACH_PROMPT = (Path(__file__).parent / "prompts" / f"{COACH_VERSION}.txt").read_text(
    encoding="utf-8"
)
COACH_HASH = f"{COACH_VERSION}-{hashlib.sha256(COACH_PROMPT.encode()).hexdigest()[:12]}"
MAX_EXPLANATION = 300
_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)

# Words that claim support. In a suggestion they are allowed only if the author used them too:
# "the evidence shows" must never appear on the author's behalf.
_SUPPORT = re.compile(
    r"\b(evidence|studies|study|research|researchers|data|statistics?|proof|proven|proves?|"
    r"science|scientific|scientists?|experts?|surveys?|well[- ]known|facts?)\b|\d+(?:[.,]\d+)?\s?%",
    re.IGNORECASE,
)

KIND = {
    "person": "aimed at the person rather than their point",
    "argument": "a problem in how the argument is made",
    "unsupported": "a claim stated with nothing behind it",
}


@dataclass(frozen=True)
class Coaching:
    """In memory only, for the length of one card. The status is what gets recorded."""

    explanation: str
    suggestion: str | None
    # offered: a rewrite is shown. declined: the writer offered none. withheld: the app
    # removed one that failed its checks (added support, too long, empty or unchanged).
    # self_flagged: the classifier would have flagged the rewrite itself, so it is not offered.
    status: str = "offered"


def writer_view(text: str, thread: Thread | None) -> str:
    """The thread as the writer sees it: like the classifier's, but with the author's own
    earlier lines marked, so their words are never mistaken for someone else's."""
    if thread is None or not thread.before:
        return f"MESSAGE: {text}"
    lines = ["CONVERSATION SO FAR"]
    for line in thread.before:
        mark = " (the author, earlier)" if line.pseudonym == thread.author else ""
        lines.append(f"{line.pseudonym}{mark}: {line.text}")
    lines += ["", f"MESSAGE BY {thread.author}: {text}"]
    return "\n".join(lines)


def signal_of(verdict: Verdict) -> str:
    if verdict.line_id == UNSUPPORTED:
        return "unsupported"
    return "person" if verdict.route == Route.PERSON else "argument"


def added_support(suggestion: str, text: str) -> bool:
    """True if the suggestion claims support (evidence, studies, numbers) the author did not."""
    original = text.lower()
    return any(m.group(0).lower() not in original for m in _SUPPORT.finditer(suggestion))


def validate(explanation: object, suggestion: object, text: str, char_cap: int) -> Coaching:
    """An unusable explanation makes the card fail open. A bad or dishonest suggestion is
    withheld instead: the explanation still shows, without a rewrite to take."""
    if not isinstance(explanation, str):
        raise UnusableOutput("arm_b_unusable")
    explanation = explanation.strip()
    if not explanation or len(explanation) > MAX_EXPLANATION:
        raise UnusableOutput("arm_b_unusable")
    if suggestion is None:
        return Coaching(explanation, None, "declined")
    if not isinstance(suggestion, str):
        raise UnusableOutput("arm_b_unusable")
    suggestion = suggestion.strip()
    if (
        not suggestion
        or len(suggestion) > char_cap
        or suggestion == text.strip()
        or added_support(suggestion, text)
    ):
        return Coaching(explanation, None, "withheld")
    return Coaching(explanation, suggestion, "offered")


class Coach(Protocol):
    name: str
    prompt_hash: str | None

    async def coach(
        self, text: str, verdict: Verdict, thread: Thread | None, char_cap: int
    ) -> Coaching: ...


class LiteLLMCoach:
    name = "litellm"
    prompt_hash = COACH_HASH

    def __init__(self, *, model: str, api_base: str, api_key: SecretStr, temperature: float = 0.0):
        self.model = model
        self._api_base = api_base
        self._api_key = api_key
        self._temperature = temperature

    async def coach(
        self, text: str, verdict: Verdict, thread: Thread | None, char_cap: int
    ) -> Coaching:
        brief = "\n".join(
            [
                f"AUTHOR: {thread.author if thread else 'the author'}",
                f"KIND OF PROBLEM: {KIND[signal_of(verdict)]}",
                f"TRIGGERING WORDS: {verdict.span}",
                f"CHARACTER LIMIT FOR THE REWRITE: {char_cap}",
                "",
                writer_view(text, thread),
            ]
        )
        try:
            response = await litellm.acompletion(
                model=self.model,
                api_base=self._api_base,
                api_key=self._api_key.get_secret_value(),
                messages=[
                    {"role": "system", "content": COACH_PROMPT},
                    {"role": "user", "content": brief},
                ],
                temperature=self._temperature,
                max_tokens=300,
                stream=False,
            )
        except litellm.Timeout:
            raise TimeoutError from None
        raw = (response.choices[0].message.content or "").strip()
        fenced = _FENCE.match(raw)
        try:
            data = json.loads(fenced.group(1) if fenced else raw)
        except json.JSONDecodeError:
            # As with the check: the model sometimes reasons out loud first. Take the last
            # complete object; validate() still applies to it.
            data = last_object(raw, "explanation")
            if data is None:
                raise UnusableOutput("arm_b_unusable") from None
        if not isinstance(data, dict):
            raise UnusableOutput("arm_b_unusable")
        return validate(data.get("explanation"), data.get("rewrite"), text, char_cap)


class TemplateCoach:
    """Stands in for the model with the fixed-pattern backends, so Arm B can be tried and
    tested without a proxy key. Crude on purpose: it removes the triggering words."""

    name = "template"
    prompt_hash = None

    EXPLANATION = {
        "person": "This part is about the person rather than their point, and others may "
        "read it as an attack.",
        "argument": "This part may not hold up as it stands: the step it takes is bigger "
        "than what supports it.",
        "unsupported": "This states something as fact without saying what it is based on, "
        "so others have nothing to weigh.",
    }

    async def coach(
        self, text: str, verdict: Verdict, thread: Thread | None, char_cap: int
    ) -> Coaching:
        signal = signal_of(verdict)
        if signal == "unsupported":
            suggestion = f"In my view, {text[0].lower()}{text[1:]}" if text else text
        else:
            suggestion = " ".join(text.replace(verdict.span or "", "").split()).strip(" ,.;")
            suggestion = f"{suggestion[:1].upper()}{suggestion[1:]}." if suggestion else ""
        if not suggestion or suggestion == text:
            suggestion = "I see this differently, and I would like to hear your reasons."
        return validate(self.EXPLANATION[signal], suggestion[:char_cap], text, char_cap)
