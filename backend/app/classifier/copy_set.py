"""The fixed set of card copy. The classifier selects a line; it never writes one.

Changing any text here changes COPY_HASH, which is recorded on every decision row.
"""

import hashlib
import json
from dataclasses import asdict, dataclass

from app.classifier.base import Route

# v2: ids and set from doc/meta/CLASSIFIER.md section 4.
# v3: plainer wording for arg_every_step.
# v4: arg_unsupported, for claims stated with nothing behind them.
COPY_VERSION = "2026-09-v4"


@dataclass(frozen=True)
class Line:
    id: str
    route: Route
    headline: str | None
    body: str


# The person route has one line and always will (CLASSIFIER.md section 4).
LINES: dict[str, Line] = {
    line.id: line
    for line in [
        Line(
            id="person_about_person",
            route=Route.PERSON,
            headline="Everyone in your group will read this.",
            body="This reads as being about the person, not the point.",
        ),
        Line("arg_only_options", Route.ARGUMENT, None, "Are those the only options here?"),
        Line("arg_one_case", Route.ARGUMENT, None, "Does that follow from one case?"),
        Line(
            "arg_every_step", Route.ARGUMENT, None, "Is each step in this chain certain to happen?"
        ),
        Line("arg_unsupported", Route.ARGUMENT, None, "What is this based on?"),
        Line(
            "arg_doing_the_work",
            Route.ARGUMENT,
            None,
            "Is that step doing the work you think it is?",
        ),
    ]
}

# The one argument line with its own threshold and its own colour on the card.
UNSUPPORTED = "arg_unsupported"

COPY_HASH = hashlib.sha256(
    json.dumps([asdict(line) for line in LINES.values()], sort_keys=True).encode()
).hexdigest()[:12]
