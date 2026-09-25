"""Everything the application writes to the database during a session.

The reveal is computed here from the decision log, never transcribed (OVERVIEW rule 18).
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.classifier.base import Route
from app.classifier.copy_set import UNSUPPORTED
from app.db.tables import (
    DecisionLogRow,
    SessionRecord,
    StoredMessage,
    StoredParticipant,
)
from app.domain.decision import WANTED_TO_SPEAK, AuthorAction, DecisionRow, Outcome


@dataclass
class ConditionTotals:
    messages: int = 0
    checks: int = 0
    wanted_to_speak: int = 0
    wanted_person: int = 0  # Of those: aimed at the person,
    wanted_argument: int = 0  # at how the argument is made,
    wanted_unsupported: int = 0  # or a claim with nothing behind it.
    shown: int = 0
    send_as_is: int = 0
    accepted: int = 0  # Arm B only: sent the suggested rewrite.
    revised: int = 0
    dont_send: int = 0
    dropped: int = 0
    contested: int = 0


# The two arms since 2026-09-25; sessions from before carry the old pair.
ARMS = ("arm_a", "arm_b")
LEGACY = ("moderated", "unmoderated")


@dataclass
class PooledReveal:
    """Totals per condition, pooled across rooms, never per room (OVERVIEW rule 17)."""

    conditions: dict[str, ConditionTotals] = field(default_factory=dict)


class Recorder:
    def __init__(self, sessionmaker: async_sessionmaker):
        self._sessionmaker = sessionmaker

    async def open_session(self, session_id: str, created_at: datetime) -> None:
        async with self._sessionmaker() as db, db.begin():
            db.add(SessionRecord(id=session_id, created_at=created_at, config={}))

    async def start_session(self, session_id: str, started_at: datetime, config: dict) -> None:
        async with self._sessionmaker() as db, db.begin():
            record = await db.get(SessionRecord, session_id)
            record.started_at = started_at
            record.config = config

    async def end_session(self, session_id: str, ended_at: datetime) -> None:
        async with self._sessionmaker() as db, db.begin():
            record = await db.get(SessionRecord, session_id)
            record.ended_at = ended_at

    async def record_decision(self, row: DecisionRow) -> None:
        async with self._sessionmaker() as db, db.begin():
            db.add(DecisionLogRow(**asdict(row)))

    async def store_participants(self, session_id: str, seats: list[tuple[str, str, str]]) -> None:
        """seats: (pseudonym, room_label, condition). Caller checks STORE_PARTICIPANTS."""
        async with self._sessionmaker() as db, db.begin():
            db.add_all(
                StoredParticipant(session_id=session_id, pseudonym=p, room_label=r, condition=c)
                for p, r, c in seats
            )

    async def store_message(
        self, session_id: str, room_label: str, pseudonym: str, text: str, posted_at: datetime
    ) -> None:
        """Caller checks STORE_MESSAGES."""
        async with self._sessionmaker() as db, db.begin():
            db.add(
                StoredMessage(
                    session_id=session_id,
                    room_label=room_label,
                    pseudonym=pseudonym,
                    text=text,
                    posted_at=posted_at,
                )
            )

    async def pooled_reveal(self, session_id: str) -> PooledReveal:
        r = DecisionLogRow

        def count_if(condition) -> object:
            return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)

        shown = r.outcome == Outcome.SHOWN
        wanted = r.outcome.in_(list(WANTED_TO_SPEAK))
        stmt = (
            select(
                r.condition,
                count_if(r.posted.is_(True)),
                func.count(),
                count_if(wanted),
                count_if(wanted & (r.route == Route.PERSON)),
                count_if(wanted & (r.route == Route.ARGUMENT) & (r.line_id != UNSUPPORTED)),
                count_if(wanted & (r.line_id == UNSUPPORTED)),
                count_if(shown),
                count_if(shown & (r.author_action == AuthorAction.SEND_AS_IS)),
                count_if(shown & (r.author_action == AuthorAction.ACCEPTED_SUGGESTION)),
                count_if(shown & (r.author_action == AuthorAction.REVISE)),
                count_if(shown & (r.author_action == AuthorAction.DONT_SEND)),
                count_if(shown & (r.author_action == AuthorAction.DROPPED_AT_ROUND_END)),
                count_if(r.contested.is_(True)),
            )
            .where(r.session_id == session_id)
            .group_by(r.condition)
        )
        found: dict[str, ConditionTotals] = {}
        async with self._sessionmaker() as db:
            for condition, *values in (await db.execute(stmt)).all():
                found[condition] = ConditionTotals(*(int(v) for v in values))
        # Always show both sides of the pair, even one where nothing happened.
        pair = LEGACY if set(found) & set(LEGACY) else ARMS
        return PooledReveal({c: found.get(c, ConditionTotals()) for c in pair})
