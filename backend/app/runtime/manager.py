"""The live session runtime: lobby, start, the send path, the clock, the end of the round.

All state is in memory in a single process (OVERVIEW §7). The only things written out are the
session configuration, the decision log, and, when the storage flags say so, participants and
message text.
"""

import asyncio
import logging
import random
import secrets
import string
from dataclasses import asdict
from datetime import timedelta

from app.classifier.base import Classifier
from app.classifier.copy_set import COPY_HASH, COPY_VERSION
from app.config import Settings
from app.db.recorder import PooledReveal, Recorder
from app.domain.allocation import MIN_HEADCOUNT, MIN_ROOM_SIZE, deal, max_pairs, propose_pairs
from app.domain.check import CheckResult, decide_outcome, run_check
from app.domain.decision import WANTED_TO_SPEAK, AuthorAction, DecisionRow, Outcome
from app.domain.models import (
    Condition,
    Message,
    OpenCard,
    Participant,
    Phase,
    Room,
    RoundSettings,
    Session,
    TopicSnapshot,
    new_id,
    now,
)
from app.domain.pseudonyms import assign_pseudonym
from app.runtime import views
from app.runtime.hub import Hub
from app.schemas.api import FrozenConfig
from app.schemas.events import (
    AssistOff,
    BudgetUpdated,
    CardShown,
    ClockTick,
    ErrorEvent,
    MessagePosted,
    RoundEnded,
)

log = logging.getLogger(__name__)

_CODE_ALPHABET = "".join(c for c in string.ascii_uppercase + string.digits if c not in "O0I1L")


class SessionError(Exception):
    """A request that the current session state does not allow."""

    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


class SessionManager:
    def __init__(self, settings: Settings, classifier: Classifier, recorder: Recorder, hub: Hub):
        self.settings = settings
        self.classifier = classifier
        self.recorder = recorder
        self.hub = hub
        self._sessions: dict[str, Session] = {}
        self._by_code: dict[str, str] = {}
        self._by_token: dict[str, tuple[str, str]] = {}  # token -> (session id, participant id)
        self._reveals: dict[str, PooledReveal] = {}
        self._clocks: dict[str, asyncio.Task] = {}

    # ---- Lookup --------------------------------------------------------------------------

    def frozen_config(self) -> FrozenConfig:
        s = self.settings
        return FrozenConfig(
            classifier_backend=self.classifier.name,
            model=self.classifier.model,
            threshold=s.threshold,
            latency_budget_s=s.latency_budget_s,
            prompt_hash=self.classifier.prompt_hash,
            copy_version=COPY_VERSION,
            copy_hash=COPY_HASH,
            store_participants=s.store_participants,
            store_messages=s.store_messages,
            storage_mode=s.storage_mode,
        )

    def list_sessions(self) -> list[Session]:
        return list(self._sessions.values())

    def live_ids(self) -> set[str]:
        return set(self._sessions)

    def get(self, session_id: str) -> Session:
        try:
            return self._sessions[session_id]
        except KeyError:
            raise SessionError("not_found", "No such session") from None

    def by_code(self, join_code: str) -> Session:
        session_id = self._by_code.get(join_code.upper())
        if session_id is None:
            raise SessionError("not_found", "No such session")
        return self._sessions[session_id]

    def by_token(self, token: str) -> tuple[Session, Participant]:
        ids = self._by_token.get(token)
        if ids is None:
            raise SessionError("unknown_participant", "Unknown or expired participant")
        session = self._sessions[ids[0]]
        return session, session.participants[ids[1]]

    def reveal(self, session_id: str) -> PooledReveal | None:
        return self._reveals.get(session_id)

    # ---- Lifecycle -----------------------------------------------------------------------

    async def create_session(self) -> Session:
        code = self._new_code()
        session = Session(id=new_id(), join_code=code)
        self._sessions[session.id] = session
        self._by_code[code] = session.id
        await self.recorder.open_session(session.id, now())
        return session

    async def join(self, join_code: str) -> tuple[Session, Participant]:
        session = self.by_code(join_code)
        if session.phase == Phase.ENDED:
            raise SessionError("ended", "This session has ended")
        taken = {p.pseudonym for p in session.participants.values()}
        participant = Participant.create(assign_pseudonym(taken))
        session.participants[participant.id] = participant
        self._by_token[participant.token] = (session.id, participant.id)
        if session.phase == Phase.ROUND:
            # A stuck participant rejoins and is reallocated into the smallest room.
            room = min(session.rooms.values(), key=lambda r: len(r.participant_ids))
            self._seat(participant, room)
            if self.settings.store_participants:
                await self.recorder.store_participants(
                    session.id, [(participant.pseudonym, room.label, room.condition.value)]
                )
            # The room's member list changed: everyone already there gets a fresh snapshot.
            for pid in room.participant_ids:
                if pid != participant.id:
                    await self._push_room_state(session, session.participants[pid])
        await self._push_overview(session)
        return session, participant

    async def start(
        self,
        session_id: str,
        topic: TopicSnapshot,
        *,
        pairs: int | None,
        char_cap: int,
        messages_per_person: int,
        round_seconds: int,
    ) -> Session:
        session = self.get(session_id)
        if session.phase != Phase.LOBBY:
            raise SessionError("not_in_lobby", "The session has already started")
        headcount = len(session.participants)
        if headcount < MIN_HEADCOUNT:
            raise SessionError(
                "too_few",
                f"At least {MIN_HEADCOUNT} people are needed: two rooms of {MIN_ROOM_SIZE}",
            )
        pairs = min(pairs or propose_pairs(headcount), max_pairs(headcount))

        # Labels are shuffled so that "Room A" says nothing about condition.
        labels = list(string.ascii_uppercase[: pairs * 2])
        random.SystemRandom().shuffle(labels)
        rooms: dict[tuple[int, Condition], Room] = {}
        for pair in range(pairs):
            for condition in Condition:
                rooms[(pair, condition)] = Room(
                    id=new_id(), label=labels.pop(), pair=pair, condition=condition
                )
        session.rooms = {room.id: room for room in rooms.values()}
        for seat in deal(list(session.participants), pairs):
            self._seat(
                session.participants[seat.participant_id], rooms[(seat.pair, seat.condition)]
            )

        session.settings = RoundSettings(
            topic=topic,
            pairs=pairs,
            char_cap=char_cap,
            messages_per_person=messages_per_person,
            round_seconds=round_seconds,
        )
        started = now()
        session.ends_at = started + timedelta(seconds=round_seconds)
        session.phase = Phase.ROUND

        await self.recorder.start_session(
            session.id,
            started,
            {
                "frozen": self.frozen_config().model_dump(),
                "round": {**asdict(session.settings), "headcount": headcount},
            },
        )
        if self.settings.store_participants:
            await self.recorder.store_participants(
                session.id,
                [
                    (p.pseudonym, room.label, room.condition.value)
                    for p in session.participants.values()
                    if (room := session.room_of(p))
                ],
            )

        for participant in session.participants.values():
            await self._push_room_state(session, participant)
        await self._push_overview(session)
        self._clocks[session.id] = asyncio.create_task(self._run_clock(session))
        return session

    async def set_assist(self, session_id: str, on: bool) -> None:
        session = self.get(session_id)
        if session.assist_on == on:
            return
        session.assist_on = on
        if not on:
            await self.hub.to_facilitators(session.id, AssistOff())
            await self.hub.to_screens(session.id, AssistOff())
        await self._push_overview(session)

    async def end_round(self, session_id: str) -> None:
        session = self.get(session_id)
        if session.phase != Phase.ROUND:
            return
        session.phase = Phase.ENDED
        clock = self._clocks.pop(session.id, None)
        if clock is not None and clock is not asyncio.current_task():
            clock.cancel()

        # A card never blocks the round from ending: it closes and the message is dropped.
        for participant in session.participants.values():
            if participant.card is not None:
                row = participant.card.row
                row.author_action = AuthorAction.DROPPED_AT_ROUND_END
                row.contested = participant.card.contested
                participant.card = None
                await self._record(row)
            participant.busy = False

        # Message text exists for the length of the round and no longer.
        for room in session.rooms.values():
            room.messages.clear()

        await self.recorder.end_session(session.id, now())
        self._reveals[session.id] = await self.recorder.pooled_reveal(session.id)

        for participant in session.participants.values():
            await self.hub.to_participant(
                participant.id, RoundEnded(reveal=views.personal_reveal(session, participant))
            )
        await self._push_overview(session)

    async def close(self, session_id: str) -> None:
        """Forget the session in memory: pseudonyms and room assignments go with it.

        Works in any phase. A lobby session closed this way is discarded; one mid-round is
        ended first. What the database holds is untouched.
        """
        session = self.get(session_id)
        if session.phase == Phase.ROUND:
            await self.end_round(session_id)
        elif session.phase == Phase.LOBBY:
            await self.recorder.end_session(session.id, now())
        for participant in session.participants.values():
            self._by_token.pop(participant.token, None)
        # Phones still connected are told the session is gone rather than left waiting.
        await self.hub.forget_session(session.id, list(session.participants))
        self._by_code.pop(session.join_code, None)
        self._reveals.pop(session.id, None)
        del self._sessions[session.id]

    async def shutdown(self) -> None:
        for task in self._clocks.values():
            task.cancel()

    # ---- The send path -------------------------------------------------------------------

    async def send_message(
        self, session: Session, participant: Participant, client_id: str, text: str
    ) -> None:
        text = text.strip()
        room = self._require_can_send(session, participant, text)
        participant.busy = True
        try:
            result = await self._check(text)
            outcome = decide_outcome(
                result,
                threshold=self.settings.threshold,
                moderated=room.condition == Condition.MODERATED,
                assist_on=session.assist_on,
                revision=False,
            )
            row = self._row(session, room, 1, result, outcome)
            if outcome in WANTED_TO_SPEAK:
                participant.flags_this_round += 1
                participant.figures.flagged += 1
                row.flag_position = participant.flags_this_round

            if session.phase != Phase.ROUND:
                row.author_action = AuthorAction.DROPPED_AT_ROUND_END
                await self._record(row)
                return

            if outcome == Outcome.SHOWN:
                assert result.line is not None
                participant.card = OpenCard(client_id, text, result.verdict, result.line, row)
                await self.hub.to_participant(
                    participant.id,
                    CardShown(card=views.card_view(participant.card, self.settings.threshold)),
                )
                return

            row.author_action = AuthorAction.POSTED
            row.posted = True
            await self._record(row)
            await self._post(session, participant, room, client_id, text)
        finally:
            if participant.card is None:
                participant.busy = False

    async def decide(
        self, session: Session, participant: Participant, action: str, text: str | None
    ) -> None:
        card = participant.card
        room = session.room_of(participant)
        if card is None or room is None:
            raise SessionError("no_card", "There is no open card")
        row = card.row
        row.contested = card.contested

        if action == "send_as_is":
            participant.card = None
            participant.figures.send_as_is += 1
            row.author_action = AuthorAction.SEND_AS_IS
            row.posted = True
            await self._record(row)
            await self._post(session, participant, room, card.client_id, card.text)
            participant.busy = False
        elif action == "dont_send":
            participant.card = None
            participant.figures.dont_send += 1
            row.author_action = AuthorAction.DONT_SEND
            await self._record(row)
            participant.busy = False
        elif action == "revise":
            revised = (text or "").strip()
            self._require_valid_text(session, revised)  # The card stays open on a bad revision.
            participant.card = None
            participant.figures.revised += 1
            row.author_action = AuthorAction.REVISE
            await self._record(row)
            await self._send_revision(session, participant, room, card.client_id, revised)
        else:
            raise SessionError("bad_action", f"Unknown action {action!r}")

    async def contest(self, session: Session, participant: Participant) -> None:
        """Records disagreement. Does not send, change or drop the message."""
        if participant.card is None:
            raise SessionError("no_card", "There is no open card")
        if not participant.card.contested:
            participant.card.contested = True
            participant.figures.contested += 1

    async def _send_revision(
        self, session: Session, participant: Participant, room: Room, client_id: str, text: str
    ) -> None:
        """A revision is checked again but never shows a second card (OVERVIEW rule 21)."""
        try:
            result = await self._check(text)
            outcome = decide_outcome(
                result,
                threshold=self.settings.threshold,
                moderated=room.condition == Condition.MODERATED,
                assist_on=session.assist_on,
                revision=True,
            )
            row = self._row(session, room, 2, result, outcome)
            if session.phase != Phase.ROUND:
                row.author_action = AuthorAction.DROPPED_AT_ROUND_END
                await self._record(row)
                return
            row.author_action = AuthorAction.POSTED
            row.posted = True
            await self._record(row)
            await self._post(session, participant, room, client_id, text)
        finally:
            participant.busy = False

    async def _check(self, text: str) -> CheckResult:
        return await run_check(self.classifier, text, self.settings.latency_budget_s)

    async def _post(
        self, session: Session, participant: Participant, room: Room, client_id: str, text: str
    ) -> None:
        message = Message(new_id(), client_id, participant.id, participant.pseudonym, text, now())
        room.messages.append(message)
        room.message_count += 1
        # The counter drops only when a message is actually posted (OVERVIEW rule 4).
        participant.figures.posted += 1
        await self.hub.to_participants(
            room.participant_ids, MessagePosted(message=views.message_view(message))
        )
        await self.hub.to_participant(
            participant.id, BudgetUpdated(budget_left=session.budget_left(participant))
        )
        if self.settings.store_messages:
            await self.recorder.store_message(
                session.id, room.label, participant.pseudonym, text, message.posted_at
            )
        await self._push_overview(session)

    def _row(
        self, session: Session, room: Room, check_number: int, result: CheckResult, outcome: Outcome
    ) -> DecisionRow:
        verdict = result.verdict
        return DecisionRow(
            session_id=session.id,
            condition=room.condition.value,
            check_number=check_number,
            outcome=outcome,
            flagged=verdict.flagged,
            route=verdict.route.value if verdict.route else None,
            move=verdict.move,
            line_id=verdict.line_id,
            confidence=verdict.confidence if verdict.flagged else None,
            threshold=self.settings.threshold,
            latency_ms=result.latency_ms,
            backend=self.classifier.name,
            model=self.classifier.model,
            prompt_hash=self.classifier.prompt_hash,
            copy_hash=COPY_HASH,
            fail_reason=result.fail_reason,
            store_participants=self.settings.store_participants,
            store_messages=self.settings.store_messages,
        )

    async def _record(self, row: DecisionRow) -> None:
        # A failing database must never stop a message in front of the room.
        try:
            await self.recorder.record_decision(row)
        except Exception:
            log.exception("failed to record decision row")

    # ---- Validation ----------------------------------------------------------------------

    def _require_can_send(self, session: Session, participant: Participant, text: str) -> Room:
        room = session.room_of(participant)
        if session.phase != Phase.ROUND or room is None:
            raise SessionError("not_in_round", "The round is not running")
        if participant.busy:
            raise SessionError("busy", "Your previous message is still being sent")
        if session.budget_left(participant) <= 0:
            raise SessionError("no_budget", "You have used all your messages")
        self._require_valid_text(session, text)
        return room

    @staticmethod
    def _require_valid_text(session: Session, text: str) -> None:
        if not text:
            raise SessionError("empty", "The message is empty")
        if session.settings and len(text) > session.settings.char_cap:
            raise SessionError("too_long", "The message is over the character limit")

    # ---- Pushing snapshots ---------------------------------------------------------------

    async def push_error(self, participant_id: str, error: SessionError) -> None:
        await self.hub.to_participant(
            participant_id, ErrorEvent(code=error.code, detail=error.detail)
        )

    async def _push_room_state(self, session: Session, participant: Participant) -> None:
        await self.hub.to_participant(
            participant.id, views.room_state(session, participant, self.settings.threshold)
        )

    async def _push_overview(self, session: Session) -> None:
        reveal = self._reveals.get(session.id)
        await self.hub.to_facilitators(session.id, views.console_state(session, reveal))
        await self.hub.to_screens(session.id, views.screen_state(session, reveal))

    async def _run_clock(self, session: Session) -> None:
        try:
            while (remaining := session.remaining_seconds()) > 0:
                tick = ClockTick(remaining_seconds=remaining)
                await self.hub.to_participants(list(session.participants), tick)
                await self.hub.to_facilitators(session.id, tick)
                await self.hub.to_screens(session.id, tick)
                await asyncio.sleep(1)
            await self.end_round(session.id)
        except asyncio.CancelledError:
            pass
        except Exception:
            log.exception("session clock failed")

    # ---- Helpers -------------------------------------------------------------------------

    @staticmethod
    def _seat(participant: Participant, room: Room) -> None:
        participant.room_id = room.id
        room.participant_ids.append(participant.id)

    def _new_code(self) -> str:
        while True:
            code = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(6))
            if code not in self._by_code:
                return code
