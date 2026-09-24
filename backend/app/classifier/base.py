"""The classifier contract.

A classifier answers one binary question about one message: is it aimed at the person or at
the argument? It never writes card copy. It picks a line id from the fixed copy set.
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

    @classmethod
    def clean(cls) -> "Verdict":
        return cls(flagged=False)


class Classifier(Protocol):
    name: str
    model: str
    prompt_hash: str | None

    async def check(self, text: str) -> Verdict: ...
