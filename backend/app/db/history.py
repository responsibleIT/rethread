"""Reading past sessions back out of the database, for the console's history view.

Everything here is after the fact. What a session stored is decided by the storage flags in
force when it ran, recorded on its configuration; this module only reads what is there.
"""

from collections import defaultdict
from dataclasses import asdict

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db.recorder import Recorder
from app.db.tables import DecisionLogRow, SessionRecord, StoredMessage, StoredParticipant
from app.schemas.api import (
    RoomTranscript,
    SessionDetail,
    SessionSummary,
    StoredMessageView,
)
from app.schemas.events import ConditionTotalsView, PooledRevealView


class HistoryRepository:
    def __init__(self, sessionmaker: async_sessionmaker, recorder: Recorder):
        self._sessionmaker = sessionmaker
        self._recorder = recorder

    async def list(self, live_ids: set[str]) -> list[SessionSummary]:
        posted = func.coalesce(func.sum(case((DecisionLogRow.posted.is_(True), 1), else_=0)), 0)
        counts = (
            select(DecisionLogRow.session_id, posted.label("messages"))
            .group_by(DecisionLogRow.session_id)
            .subquery()
        )
        stmt = (
            select(SessionRecord, func.coalesce(counts.c.messages, 0))
            .outerjoin(counts, counts.c.session_id == SessionRecord.id)
            .order_by(SessionRecord.created_at.desc())
        )
        async with self._sessionmaker() as db:
            rows = (await db.execute(stmt)).all()
        return [_summary(record, int(messages), live_ids) for record, messages in rows]

    async def get(self, session_id: str, live_ids: set[str]) -> SessionDetail | None:
        async with self._sessionmaker() as db:
            record = await db.get(SessionRecord, session_id)
            if record is None:
                return None
            participants = (
                await db.scalars(
                    select(StoredParticipant)
                    .where(StoredParticipant.session_id == session_id)
                    .order_by(StoredParticipant.room_label, StoredParticipant.pseudonym)
                )
            ).all()
            messages = (
                await db.scalars(
                    select(StoredMessage)
                    .where(StoredMessage.session_id == session_id)
                    .order_by(StoredMessage.posted_at)
                )
            ).all()

        reveal = await self._recorder.pooled_reveal(session_id)
        frozen = record.config.get("frozen", {})

        rooms: dict[str, RoomTranscript] = {}
        for p in participants:
            room = rooms.setdefault(
                p.room_label,
                RoomTranscript(
                    label=p.room_label, condition=p.condition, participants=[], messages=[]
                ),
            )
            room.participants.append(p.pseudonym)
        by_room: dict[str, list[StoredMessageView]] = defaultdict(list)
        for m in messages:
            by_room[m.room_label].append(
                StoredMessageView(pseudonym=m.pseudonym, text=m.text, posted_at=m.posted_at)
            )
        for label, room_messages in by_room.items():
            rooms.setdefault(
                label, RoomTranscript(label=label, condition="", participants=[], messages=[])
            ).messages.extend(room_messages)

        summary = _summary(
            record, reveal.moderated.messages + reveal.unmoderated.messages, live_ids
        )
        return SessionDetail(
            **summary.model_dump(),
            config=record.config,
            stored_participants=bool(frozen.get("store_participants")),
            stored_messages=bool(frozen.get("store_messages")),
            reveal=PooledRevealView(
                moderated=ConditionTotalsView(**asdict(reveal.moderated)),
                unmoderated=ConditionTotalsView(**asdict(reveal.unmoderated)),
            ),
            rooms=[rooms[label] for label in sorted(rooms)],
        )


def _summary(record: SessionRecord, messages: int, live_ids: set[str]) -> SessionSummary:
    round_config = record.config.get("round", {})
    if record.id in live_ids:
        status = "live"
    elif record.ended_at is not None:
        status = "ended" if record.started_at is not None else "discarded"
    elif record.started_at is not None:
        status = "interrupted"  # The process stopped mid-round.
    else:
        status = "not_started"
    return SessionSummary(
        id=record.id,
        status=status,
        created_at=record.created_at,
        started_at=record.started_at,
        ended_at=record.ended_at,
        topic_title=round_config.get("topic", {}).get("title"),
        headcount=round_config.get("headcount"),
        messages=messages,
    )
