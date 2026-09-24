"""The fixed set of card copy. The classifier selects a line; it never writes one.

Changing any text here changes COPY_HASH, which is recorded on every decision row.
"""

import hashlib
import json
from dataclasses import asdict, dataclass

from app.classifier.base import Route

COPY_VERSION = "2026-09-v1"


@dataclass(frozen=True)
class Line:
    id: str
    route: Route
    headline: str | None
    body: str


LINES: dict[str, Line] = {
    line.id: line
    for line in [
        Line(
            id="person.default",
            route=Route.PERSON,
            headline="Everyone in your group will read this.",
            body="This reads as being about the person, not the point.",
        ),
        Line("argument.options", Route.ARGUMENT, None, "Are those the only options here?"),
        Line("argument.one_case", Route.ARGUMENT, None, "Does that follow from one case?"),
        Line(
            "argument.chain",
            Route.ARGUMENT,
            None,
            "Is every step here as likely as the first?",
        ),
        Line(
            "argument.cause",
            Route.ARGUMENT,
            None,
            "Does the one thing really cause the other?",
        ),
    ]
}

COPY_HASH = hashlib.sha256(
    json.dumps([asdict(line) for line in LINES.values()], sort_keys=True).encode()
).hexdigest()[:12]
