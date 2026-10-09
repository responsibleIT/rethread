"""The classifier contract.

A classifier answers one binary question about one message: is it aimed at the person or at
the argument? It never writes card copy. It picks a line id from the fixed copy set.

It may be shown the room's preceding messages as context, so it can tell what the message is
replying to. The verdict is always about the message itself (doc/meta/CLASSIFIER.md section 3).
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class Route(StrEnum):
    PERSON = "person"
    ARGUMENT = "argument"


@dataclass(frozen=True)
class Verdict:
    flagged: bool
    route: Route | None = None
    move: str | None = None
    span: str | None = None
    confidence: float = 0.0
    line_id: str | None = None
    prompt_tokens: int | None = None  # Instrumentation; model backend only.

    @classmethod
    def clean(cls) -> "Verdict":
        return cls(flagged=False)


@dataclass(frozen=True)
class ContextLine:
    """One earlier message in the room, as the classifier sees it. Never stored or logged."""

    pseudonym: str
    text: str


@dataclass(frozen=True)
class Thread:
    """Who wrote the message being judged, and the room's messages just before it."""

    author: str
    before: tuple[ContextLine, ...] = ()
    # The round's topic and proposition. Sent only by prompts that expect it (v12 on).
    topic: str | None = None


class Classifier(Protocol):
    name: str
    model: str
    prompt_hash: str | None

    async def check(self, text: str, thread: Thread | None = None) -> Verdict: ...
