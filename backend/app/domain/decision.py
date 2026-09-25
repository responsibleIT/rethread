"""The decision row: one per check, the only thing the system keeps (OVERVIEW §6).

It carries no text, no pseudonym, no author identifier and no room key. Keep it that way.
"""

from dataclasses import dataclass
from enum import StrEnum


class Outcome(StrEnum):
    NO_FLAG = "no_flag"
    FAILED_OPEN = "failed_open"
    BELOW_THRESHOLD = "below_threshold"
    SHOWN = "shown"
    SUPPRESSED_UNMODERATED = "suppressed_unmoderated"
    SUPPRESSED_ASSIST_OFF = "suppressed_assist_off"
    SUPPRESSED_REVISION = "suppressed_revision"


# Outcomes where the tool wanted to say something to the author.
WANTED_TO_SPEAK = (
    Outcome.SHOWN,
    Outcome.SUPPRESSED_UNMODERATED,
    Outcome.SUPPRESSED_ASSIST_OFF,
)


class AuthorAction(StrEnum):
    POSTED = "posted"  # No card; the message went straight through.
    SEND_AS_IS = "send_as_is"
    ACCEPTED_SUGGESTION = "accepted_suggestion"  # Arm B only: sent the model's rewrite.
    REVISE = "revise"
    DONT_SEND = "dont_send"
    DROPPED_AT_ROUND_END = "dropped_at_round_end"


@dataclass
class DecisionRow:
    session_id: str
    condition: str
    check_number: int  # 1 for the first check of an attempt, 2 for the revision.
    outcome: Outcome
    flagged: bool
    route: str | None
    move: str | None
    line_id: str | None
    confidence: float | None
    threshold: float
    latency_ms: int
    backend: str
    model: str
    prompt_hash: str | None
    copy_hash: str
    fail_reason: str | None = None
    author_action: AuthorAction | None = None
    posted: bool = False
    contested: bool = False
    flag_position: int | None = None  # Nth flag in this author's round; the person is not kept.
    context_messages: int = 0  # The CONTEXT_MESSAGES setting in force.
    context_sent: int = 0  # How many preceding messages actually went with this check.
    prompt_tokens: int | None = None  # Model backend only.
    generation_ms: int | None = None  # Arm B only: time spent writing the explanation.
    suggestion_status: str | None = None  # Arm B only: offered, declined or withheld.
    store_participants: bool = False
    store_messages: bool = False
