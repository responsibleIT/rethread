"""In-memory state for a live session. Nothing here is persisted directly.

Room state lives in process memory by design (single instance, see OVERVIEW §7). Message text
and pseudonyms exist here for the length of the round and nowhere else unless the storage
flags say otherwise.
"""

import secrets
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from app.classifier.base import Verdict
from app.classifier.copy_set import Line
from app.domain.decision import DecisionRow
from app.domain.temperature import Level, Thermometer


class Condition(StrEnum):
    """Both arms have the tool; they differ in how it speaks (doc/meta/OVERVIEW.md section 3).

    Sessions recorded before the change carry "moderated" / "unmoderated" in the log.
    """

    ARM_A = "arm_a"  # Plain: one fixed line, no rewrite.
    ARM_B = "arm_b"  # Conversational: explains itself and offers a rewrite.


class Phase(StrEnum):
    LOBBY = "lobby"
    ROUND = "round"
    ENDED = "ended"


def new_id() -> str:
    return uuid.uuid4().hex


def now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class TopicSnapshot:
    """The topic as it was read on the day. Later library edits never rewrite it."""

    id: int
    title: str
    proposition: str
    context: str


@dataclass(frozen=True)
class RoundSettings:
    topic: TopicSnapshot
    arms: tuple[str, ...]  # One per room, in room order.
    char_cap: int
    messages_per_person: int
    round_seconds: int


@dataclass
class PersonalFigures:
    """Only ever shown on the participant's own phone."""

    posted: int = 0
    flagged: int = 0  # Times the tool spoke, or would have spoken.
    flagged_person: int = 0
    flagged_argument: int = 0
    flagged_unsupported: int = 0
    accepted: int = 0  # Arm B only: took the suggested rewrite.
    send_as_is: int = 0
    revised: int = 0
    dont_send: int = 0
    contested: int = 0


@dataclass
class OpenCard:
    client_id: str
    text: str
    verdict: Verdict
    line: Line
    row: DecisionRow
    contested: bool = False
    # Arm B only. Written by the model, shown to the author, never stored.
    explanation: str | None = None
    suggestion: str | None = None


@dataclass
class Participant:
    id: str
    token: str
    pseudonym: str
    room_id: str | None = None
    busy: bool = False  # A check is in flight or a card is open.
    card: OpenCard | None = None
    flags_this_round: int = 0
    figures: PersonalFigures = field(default_factory=PersonalFigures)
    # Presence. A dropped socket is routine on a phone; only a long absence counts as "left".
    connected: bool = False
    disconnected_at: datetime | None = None
    away: bool = False

    @classmethod
    def create(cls, pseudonym: str) -> "Participant":
        return cls(id=new_id(), token=secrets.token_urlsafe(24), pseudonym=pseudonym)


@dataclass
class Message:
    id: str
    client_id: str
    author_id: str
    pseudonym: str
    text: str
    posted_at: datetime


class NoticeKind(StrEnum):
    JOINED = "joined"
    LEFT = "left"
    BACK = "back"


@dataclass(frozen=True)
class Notice:
    """A presence line in the thread. Lives and dies with the round's messages."""

    kind: NoticeKind
    pseudonym: str
    at: datetime


@dataclass
class Room:
    id: str
    label: str
    index: int
    condition: Condition
    participant_ids: list[str] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)
    # Kept after the round, when message text is gone.
    message_count: int = 0
    # Who is typing in the composer, and until when. Presence only: never stored.
    typing: dict[str, datetime] = field(default_factory=dict)
    notices: list[Notice] = field(default_factory=list)
    # The big screen's weather for this room, and the roughest it got this round.
    thermometer: Thermometer = field(default_factory=Thermometer)
    temperature: Level = Level.CALM
    peak_temperature: Level = Level.CALM

    def typing_pseudonyms(self, participants: dict[str, "Participant"]) -> list[str]:
        return sorted(participants[pid].pseudonym for pid in self.typing)

    def members(self, participants: dict[str, "Participant"]) -> list[str]:
        return sorted(participants[pid].pseudonym for pid in self.participant_ids)

    def away(self, participants: dict[str, "Participant"]) -> list[str]:
        return sorted(
            participants[pid].pseudonym for pid in self.participant_ids if participants[pid].away
        )


@dataclass
class Session:
    id: str
    join_code: str
    phase: Phase = Phase.LOBBY
    participants: dict[str, Participant] = field(default_factory=dict)
    rooms: dict[str, Room] = field(default_factory=dict)
    settings: RoundSettings | None = None
    ends_at: datetime | None = None
    assist_on: bool = True

    def remaining_seconds(self) -> int:
        if self.ends_at is None:
            return self.settings.round_seconds if self.settings else 0
        return max(0, round((self.ends_at - now()).total_seconds()))

    def room_of(self, participant: Participant) -> Room | None:
        return self.rooms.get(participant.room_id) if participant.room_id else None

    def budget_left(self, participant: Participant) -> int:
        if self.settings is None:
            return 0
        return self.settings.messages_per_person - participant.figures.posted

    @property
    def total_messages(self) -> int:
        return sum(room.message_count for room in self.rooms.values())
