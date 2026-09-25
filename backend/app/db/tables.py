"""Persistent tables. Participant and message tables are written only when the storage flags
are on; everything else is safe to keep in a no-retention session."""

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    proposition: Mapped[str] = mapped_column(Text)
    context: Mapped[str] = mapped_column(Text)
    notes: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SessionRecord(Base):
    """The exact configuration in force for one session, written at Start."""

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    observations: Mapped[str] = mapped_column(Text, default="")


class DecisionLogRow(Base):
    """One line per check. No text, no pseudonym, no author identifier, no room key."""

    __tablename__ = "decision_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    condition: Mapped[str] = mapped_column(String(16))
    check_number: Mapped[int] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(String(32))
    flagged: Mapped[bool] = mapped_column(Boolean)
    route: Mapped[str | None] = mapped_column(String(16))
    move: Mapped[str | None] = mapped_column(String(64))
    line_id: Mapped[str | None] = mapped_column(String(64))
    confidence: Mapped[float | None] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    latency_ms: Mapped[int] = mapped_column(Integer)
    backend: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(64))
    prompt_hash: Mapped[str | None] = mapped_column(String(64))
    copy_hash: Mapped[str] = mapped_column(String(64))
    fail_reason: Mapped[str | None] = mapped_column(String(64))
    author_action: Mapped[str | None] = mapped_column(String(32))
    posted: Mapped[bool] = mapped_column(Boolean)
    contested: Mapped[bool] = mapped_column(Boolean)
    flag_position: Mapped[int | None] = mapped_column(Integer)
    context_messages: Mapped[int] = mapped_column(Integer, default=0)
    context_sent: Mapped[int] = mapped_column(Integer, default=0)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    generation_ms: Mapped[int | None] = mapped_column(Integer)
    suggestion_status: Mapped[str | None] = mapped_column(String(16))
    store_participants: Mapped[bool] = mapped_column(Boolean)
    store_messages: Mapped[bool] = mapped_column(Boolean)


class StoredParticipant(Base):
    """Written only when STORE_PARTICIPANTS is on."""

    __tablename__ = "stored_participants"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"), index=True)
    pseudonym: Mapped[str] = mapped_column(String(64))
    room_label: Mapped[str] = mapped_column(String(16))
    condition: Mapped[str] = mapped_column(String(16))


class StoredMessage(Base):
    """Written only when STORE_MESSAGES is on (development corpus)."""

    __tablename__ = "stored_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"), index=True)
    room_label: Mapped[str] = mapped_column(String(16))
    pseudonym: Mapped[str] = mapped_column(String(64))
    text: Mapped[str] = mapped_column(Text)
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
