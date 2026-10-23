"""The socket protocol (OVERVIEW §7). Every frame is JSON with a `type` discriminator.

These models are added to the OpenAPI schema so the client types are generated, not written.
"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

# ---- Shared shapes -----------------------------------------------------------------------


class TopicView(BaseModel):
    title: str
    proposition: str
    context: str


class MessageView(BaseModel):
    id: str
    client_id: str
    pseudonym: str
    text: str
    posted_at: datetime


class NoticeView(BaseModel):
    kind: Literal["joined", "left", "back"]
    pseudonym: str
    at: datetime


class CardView(BaseModel):
    """Shown only on the author's own phone."""

    client_id: str
    text: str
    span: str
    route: Literal["person", "argument"]
    # What kind of thing this is, for the card's colour: never a severity.
    signal: Literal["person", "argument", "unsupported"]
    arm: Literal["arm_a", "arm_b"]
    headline: str | None
    body: str
    # Arm B only: written by the model, shown here, never stored.
    explanation: str | None = None
    suggestion: str | None = None
    # For the disagree panel only. Never rendered on the card itself.
    move: str
    confidence: float
    threshold: float


class PersonalReveal(BaseModel):
    """Only on that person's own phone (OVERVIEW rule 12)."""

    arm: str
    posted: int
    flagged: int
    flagged_person: int
    flagged_argument: int
    flagged_unsupported: int
    accepted: int
    send_as_is: int
    revised: int
    dont_send: int
    contested: int


class ConditionTotalsView(BaseModel):
    messages: int
    checks: int
    wanted_to_speak: int
    wanted_person: int
    wanted_argument: int
    wanted_unsupported: int
    shown: int
    send_as_is: int
    accepted: int
    revised: int
    dont_send: int
    dropped: int
    contested: int


class PooledRevealView(BaseModel):
    """Pooled by condition, never by room (OVERVIEW rule 17). Keys are "arm_a" and "arm_b";
    sessions from before the two arms have "moderated" and "unmoderated"."""

    conditions: dict[str, ConditionTotalsView]


class DebugCheckView(BaseModel):
    """One check with its message, for the DEBUG_CONSOLE feed only. Never stored."""

    at: datetime
    room_label: str
    pseudonym: str
    text: str
    check_number: int
    outcome: str
    route: str | None
    move: str | None
    line_id: str | None
    confidence: float | None
    threshold: float
    latency_ms: int
    fail_reason: str | None
    author_action: str | None
    contested: bool
    context_sent: int
    prompt_tokens: int | None
    condition: str
    generation_ms: int | None
    explanation: str | None
    suggestion: str | None
    suggestion_status: str | None


class RoomCount(BaseModel):
    """What the facilitator sees per room: size, message count and the arm they chose for it.
    Never flag counts, content or who is in it."""

    label: str
    arm: str
    size: int
    message_count: int


# ---- Server to client --------------------------------------------------------------------


class RoomState(BaseModel):
    """A full snapshot, sent on join and on every reconnect. Never a diff."""

    type: Literal["room_state"] = "room_state"
    phase: Literal["lobby", "round", "ended"]
    pseudonym: str
    room_label: str | None = Field(
        default=None,
        description="This participant's room number, as on the big screen. Never its arm.",
    )
    members: list[str] = Field(description="Pseudonyms in this participant's room, for @mentions.")
    away: list[str] = Field(description="Members gone long enough to count as having left.")
    headcount: int = Field(description="People in the session; shown in the lobby.")
    topic: TopicView | None
    remaining_seconds: int
    char_cap: int
    budget_left: int
    latency_budget_s: float = Field(
        description="The server's check budget. The phone waits a little longer, never less."
    )
    messages: list[MessageView]
    card: CardView | None
    reveal: PersonalReveal | None
    typing: list[str] = Field(description="Pseudonyms typing in this room right now.")
    notices: list[NoticeView] = Field(description="Joined / left / back lines for the thread.")


class MessagePosted(BaseModel):
    type: Literal["message_posted"] = "message_posted"
    message: MessageView


class CardShown(BaseModel):
    type: Literal["card"] = "card"
    card: CardView


class ClockTick(BaseModel):
    type: Literal["clock_tick"] = "clock_tick"
    remaining_seconds: int


class BudgetUpdated(BaseModel):
    type: Literal["budget_updated"] = "budget_updated"
    budget_left: int


class TypingUpdated(BaseModel):
    """Who in the room is typing. Includes the recipient; the client leaves itself out."""

    type: Literal["typing_updated"] = "typing_updated"
    typing: list[str]


class PresenceUpdated(BaseModel):
    """Someone joined, left or came back. Carries the room's member lists in full."""

    type: Literal["presence"] = "presence"
    notice: NoticeView
    members: list[str]
    away: list[str]


class RoundEnded(BaseModel):
    type: Literal["round_ended"] = "round_ended"
    reveal: PersonalReveal


class DebugCheckAdded(BaseModel):
    type: Literal["debug_check"] = "debug_check"
    check: DebugCheckView


class AssistOff(BaseModel):
    type: Literal["assist_off"] = "assist_off"


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    code: str
    detail: str


class RoundDefaults(BaseModel):
    """What the start form opens with. From the DEFAULT_* settings; editable per session."""

    round_minutes: float
    char_cap: int
    messages_per_person: int


class ConsoleState(BaseModel):
    """Facilitator console snapshot."""

    type: Literal["console_state"] = "console_state"
    session_id: str
    join_code: str
    phase: Literal["lobby", "round", "ended"]
    headcount: int
    proposed_rooms: int = Field(description="The fewest rooms of at most five people.")
    min_rooms: int = Field(description="Fewest rooms that keep every room at five or fewer.")
    max_rooms: int = Field(description="Most rooms that keep every room at two or more.")
    min_headcount: int
    topic: TopicView | None
    remaining_seconds: int
    assist_on: bool
    rooms: list[RoomCount]
    reveal: PooledRevealView | None
    round_defaults: RoundDefaults
    debug_checks: list[DebugCheckView] | None = Field(
        default=None, description="Only with DEBUG_CONSOLE on; newest first."
    )


# Shown as weather, from calm to storm.
Temperature = Literal["calm", "windy", "rain", "storm"]


class RoomWeather(BaseModel):
    """One room on the big screen: its label and weather, never its arm or who is in it."""

    label: str
    weather: Temperature
    roughest: Temperature


class ScreenState(BaseModel):
    """Room screen snapshot: topic, clock, total messages, each room's weather, and
    the pooled reveal at the end."""

    type: Literal["screen_state"] = "screen_state"
    phase: Literal["lobby", "round", "ended"]
    join_code: str
    headcount: int
    topic: TopicView | None
    remaining_seconds: int
    total_messages: int
    # One gauge per room, by label (app/domain/temperature.py).
    rooms: list[RoomWeather]
    reveal: PooledRevealView | None


ServerEvent = Annotated[
    RoomState
    | MessagePosted
    | CardShown
    | ClockTick
    | BudgetUpdated
    | TypingUpdated
    | PresenceUpdated
    | RoundEnded
    | AssistOff
    | DebugCheckAdded
    | ErrorEvent
    | ConsoleState
    | ScreenState,
    Field(discriminator="type"),
]

# ---- Client to server --------------------------------------------------------------------


class Join(BaseModel):
    """First frame on every socket. Carries the credential, so it never sits in a URL."""

    type: Literal["join"] = "join"
    token: str


class SendMessage(BaseModel):
    type: Literal["send_message"] = "send_message"
    client_id: str = Field(min_length=1, max_length=64)
    text: str


class CardDecision(BaseModel):
    type: Literal["card_decision"] = "card_decision"
    action: Literal["send_as_is", "accept_suggestion", "revise", "dont_send"]
    text: str | None = Field(default=None, description="The revised text, for `revise`.")


class Contest(BaseModel):
    type: Literal["contest"] = "contest"


class Typing(BaseModel):
    """Sent from the composer only, never while revising inside a card."""

    type: Literal["typing"] = "typing"
    active: bool


ClientEvent = Annotated[
    Join | SendMessage | CardDecision | Contest | Typing, Field(discriminator="type")
]

client_event_adapter: TypeAdapter[ClientEvent] = TypeAdapter(ClientEvent)
server_event_adapter: TypeAdapter[ServerEvent] = TypeAdapter(ServerEvent)
