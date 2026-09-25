"""REST request and response bodies."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.events import PooledRevealView


class FrozenConfig(BaseModel):
    """Set before the day. Shown at the start of every session, never editable there."""

    classifier_backend: str
    model: str
    temperature: float | None = Field(description="Model backend only; null for the others.")
    threshold: float
    threshold_unsupported: float
    latency_budget_s: float
    context_messages: int
    prompt_hash: str | None
    copy_version: str
    copy_hash: str
    store_participants: bool
    store_messages: bool
    storage_mode: str
    debug_console: bool
    coach_prompt_hash: str | None = Field(description="Arm B's writer; null for the template.")


class TopicIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    proposition: str = Field(min_length=1)
    context: str = ""
    notes: str = ""


class TopicOut(TopicIn):
    id: int


class SessionCreated(BaseModel):
    id: str
    join_code: str


class StartRequest(BaseModel):
    topic_id: int
    arms: list[Literal["arm_a", "arm_b"]] | None = Field(
        default=None,
        min_length=1,
        description="One arm per room, in room order. Omit for the proposed rooms, A and B "
        "alternating.",
    )
    # Omitted values fall back to the DEFAULT_* settings on the server.
    char_cap: int | None = Field(default=None, ge=40, le=2000)
    messages_per_person: int | None = Field(default=None, ge=1, le=100)
    round_seconds: int | None = Field(default=None, ge=30, le=60 * 60)


class AssistRequest(BaseModel):
    on: bool


class JoinInfo(BaseModel):
    """What the consent screen needs before a participant commits."""

    phase: str
    storage_mode: str
    stores_messages: bool


class JoinRequest(BaseModel):
    consent: bool


class Joined(BaseModel):
    token: str
    pseudonym: str


class SessionSummary(BaseModel):
    """A session as recorded in the database, live or not."""

    id: str
    status: Literal["live", "not_started", "discarded", "interrupted", "ended"]
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None
    topic_title: str | None
    headcount: int | None
    messages: int = Field(description="Posted messages, counted from the decision log.")


class StoredMessageView(BaseModel):
    pseudonym: str
    text: str
    posted_at: datetime


class RoomTranscript(BaseModel):
    label: str
    condition: str
    participants: list[str]
    messages: list[StoredMessageView]


class SessionDetail(SessionSummary):
    config: dict
    stored_participants: bool
    stored_messages: bool
    reveal: PooledRevealView
    rooms: list[RoomTranscript] = Field(
        description="Empty unless participants were stored; messages empty unless stored."
    )
