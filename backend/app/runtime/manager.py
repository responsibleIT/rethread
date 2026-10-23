"""The live session runtime: lobby, start, the send path, the clock, the end of the round.

All state is in memory in a single process (OVERVIEW §7). The only things written out are the
session configuration, the decision log, and, when the storage flags say so, participants and
message text.
"""

import asyncio
import dataclasses
import logging
import secrets
import string
import time
from collections.abc import Sequence
from dataclasses import asdict
from datetime import timedelta

from app.classifier.base import Classifier, ContextLine, Thread, Verdict
from app.classifier.coach import Coach, Coaching, TemplateCoach, signal_of
from app.classifier.copy_set import COPY_HASH, COPY_VERSION, UNSUPPORTED
from app.classifier.parse import UnusableOutput
from app.config import Settings
from app.db.recorder import PooledReveal, Recorder
from app.domain.allocation import (
    MAX_ROOM_SIZE,
    MIN_HEADCOUNT,
    MIN_ROOM_SIZE,
    deal,
    max_rooms,
    min_rooms,
    propose_rooms,
)
from app.domain.check import CheckResult, decide_outcome, run_check
from app.domain.decision import WANTED_TO_SPEAK, AuthorAction, DecisionRow, Outcome
from app.domain.models import (
    Condition,
    Message,
    Notice,
    NoticeKind,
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
from app.domain.temperature import rougher
from app.runtime import views
from app.runtime.hub import Hub
from app.schemas.api import FrozenConfig
from app.schemas.events import (
    AssistOff,
    BudgetUpdated,
    CardShown,
    ClockTick,
    ConsoleState,
    DebugCheckAdded,
    DebugCheckView,
    ErrorEvent,
    MessagePosted,
    PresenceUpdated,
    RoundDefaults,
    RoundEnded,
    TypingUpdated,
)

log = logging.getLogger(__name__)

# A typing signal lasts this long unless the composer refreshes it.
TYPING_TTL = timedelta(seconds=5)
# Phones drop sockets all the time (locked screen, backgrounded tab). Only an absence this long
# is announced as "left"; anything shorter is invisible to the room.
AWAY_AFTER = timedelta(seconds=45)
DEBUG_FEED_SIZE = 200

_CODE_ALPHABET = "".join(c for c in string.ascii_uppercase + string.digits if c not in "O0I1L")


class SessionError(Exception):
    """A request that the current session state does not allow."""

    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


class SessionManager:
    def __init__(
        self,
        settings: Settings,
        classifier: Classifier,
        recorder: Recorder,
        hub: Hub,
        coach: Coach | None = None,
    ):
        self.settings = settings
        self.classifier = classifier
        self.recorder = recorder
        # Arm B's writer. The template stands in when none is given (tests, no model).
        self.coach = coach or TemplateCoach()
        self.hub = hub
        self._sessions: dict[str, Session] = {}
        self._by_code: dict[str, str] = {}
        self._by_token: dict[str, tuple[str, str]] = {}  # token -> (session id, participant id)
        self._reveals: dict[str, PooledReveal] = {}
        self._clocks: dict[str, asyncio.Task] = {}
        # In memory only, and only with DEBUG_CONSOLE on. Gone when the session is closed.
        self._debug_feeds: dict[str, list[DebugCheckView]] = {}

    # ---- Lookup --------------------------------------------------------------------------

    def frozen_config(self) -> FrozenConfig:
        s = self.settings
        return FrozenConfig(
            classifier_backend=self.classifier.name,
            model=self.classifier.model,
            temperature=getattr(self.classifier, "temperature", None),
            threshold=s.threshold,
            threshold_unsupported=s.threshold_unsupported,
            latency_budget_s=s.latency_budget_s,
            prompt_hash=self.classifier.prompt_hash,
            copy_version=COPY_VERSION,
            copy_hash=COPY_HASH,
            store_participants=s.store_participants,
            store_messages=s.store_messages,
            storage_mode=s.storage_mode,
            context_messages=s.context_messages,
            debug_console=s.debug_console,
            coach_prompt_hash=self.coach.prompt_hash,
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
            await self._announce(session, participant, NoticeKind.JOINED)
        elif session.phase == Phase.LOBBY:
            # The lobby shows how many are here, so the wait has some life in it.
            for other in session.participants.values():
                if other.id != participant.id:
                    await self._push_room_state(session, other)
        await self._push_overview(session)
        return session, participant

    async def start(
        self,
        session_id: str,
        topic: TopicSnapshot,
        *,
        arms: Sequence[str] | None = None,
        char_cap: int | None = None,
        messages_per_person: int | None = None,
        round_seconds: int | None = None,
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
        # The facilitator's arms, one per room; if none are given, the proposed number of
        # rooms, alternating A and B.
        if arms is None:
            arms = [
                Condition.ARM_A if i % 2 == 0 else Condition.ARM_B
                for i in range(propose_rooms(headcount))
            ]
        low, high = min_rooms(headcount), max_rooms(headcount)
        if not low <= len(arms) <= high:
            raise SessionError(
                "room_count",
                f"{headcount} people need between {low} and {high} rooms, so that every room "
                f"has {MIN_ROOM_SIZE} to {MAX_ROOM_SIZE} people",
            )
        # Anything the facilitator left out comes from the DEFAULT_* settings.
        char_cap = char_cap or self.settings.default_char_cap
        messages_per_person = messages_per_person or self.settings.default_messages_per_person
        round_seconds = round_seconds or round(self.settings.default_round_minutes * 60)

        # Rooms are numbered in the order the facilitator listed them (1, 2, 3…): numbers, so
        # that the letters A and B only ever mean the arm.
        rooms = [
            Room(id=new_id(), label=str(i + 1), index=i, condition=Condition(arm))
            for i, arm in enumerate(arms)
        ]
        session.rooms = {room.id: room for room in rooms}
        for seat in deal(list(session.participants), len(rooms)):
            self._seat(session.participants[seat.participant_id], rooms[seat.room])

        session.settings = RoundSettings(
            topic=topic,
            arms=tuple(Condition(a).value for a in arms),
            char_cap=char_cap,
            messages_per_person=messages_per_person,
            round_seconds=round_seconds,
        )
        started = now()
        session.ends_at = started + timedelta(seconds=round_seconds)
        session.phase = Phase.ROUND
        # Someone who closed the lobby tab is seated anyway; they are announced as left in time.
        for participant in session.participants.values():
            if not participant.connected and participant.disconnected_at is None:
                participant.disconnected_at = started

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
                row, text = participant.card.row, participant.card.text
                row.author_action = AuthorAction.DROPPED_AT_ROUND_END
                row.contested = participant.card.contested
                participant.card = None
                await self._record(row, session, participant, text)
            participant.busy = False

        # Message text exists for the length of the round and no longer.
        for room in session.rooms.values():
            room.messages.clear()
            room.notices.clear()
            room.typing.clear()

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
        self._debug_feeds.pop(session.id, None)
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
        # Stop "writing…" before the check runs, so a card never shows as a long pause.
        await self._set_typing(session, room, participant, False)
        participant.busy = True
        try:
            result = await self._check(session, room, participant, text)
            outcome = decide_outcome(
                result,
                threshold=self.threshold_for(result.verdict),
                assist_on=session.assist_on,
                revision=False,
            )
            row = self._row(session, room, 1, result, outcome)

            # Arm B: the model explains and offers a rewrite, within what is left of the same
            # budget. If that fails, no card at all: the message sends, and the reason is kept.
            coaching = None
            if outcome == Outcome.SHOWN and room.condition == Condition.ARM_B:
                coaching, row.generation_ms, reason = await self._coach(
                    room, participant, text, result, session
                )
                if reason:
                    outcome = row.outcome = Outcome.FAILED_OPEN
                    row.fail_reason = reason
                elif coaching:
                    row.suggestion_status = coaching.status

            if outcome in WANTED_TO_SPEAK:
                participant.flags_this_round += 1
                participant.figures.flagged += 1
                signal = signal_of(result.verdict)
                if signal == "person":
                    participant.figures.flagged_person += 1
                elif signal == "unsupported":
                    participant.figures.flagged_unsupported += 1
                else:
                    participant.figures.flagged_argument += 1
                row.flag_position = participant.flags_this_round

            if session.phase != Phase.ROUND:
                row.author_action = AuthorAction.DROPPED_AT_ROUND_END
                await self._record(row, session, participant, text)
                return

            if outcome == Outcome.SHOWN:
                assert result.line is not None
                participant.card = OpenCard(
                    client_id,
                    text,
                    result.verdict,
                    result.line,
                    row,
                    explanation=coaching.explanation if coaching else None,
                    suggestion=coaching.suggestion if coaching else None,
                )
                await self.hub.to_participant(
                    participant.id,
                    CardShown(card=views.card_view(participant.card)),
                )
                return

            row.author_action = AuthorAction.POSTED
            row.posted = True
            await self._record(row, session, participant, text)
            await self._post(session, participant, room, client_id, text, self._heat_signal(result))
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
            await self._record(row, session, participant, card.text, card)
            await self._post(
                session, participant, room, card.client_id, card.text, signal_of(card.verdict)
            )
            participant.busy = False
        elif action == "dont_send":
            participant.card = None
            participant.figures.dont_send += 1
            row.author_action = AuthorAction.DONT_SEND
            await self._record(row, session, participant, card.text, card)
            participant.busy = False
        elif action == "accept_suggestion":
            # Arm B only. The rewrite is checked again like any revision, never re-carded.
            if card.suggestion is None:
                raise SessionError("no_suggestion", "This card has no suggestion")
            suggestion = card.suggestion
            participant.card = None
            participant.figures.accepted += 1
            row.author_action = AuthorAction.ACCEPTED_SUGGESTION
            await self._record(row, session, participant, card.text, card)
            await self._send_revision(session, participant, room, card.client_id, suggestion)
        elif action == "revise":
            revised = (text or "").strip()
            self._require_valid_text(session, revised)  # The card stays open on a bad revision.
            participant.card = None
            participant.figures.revised += 1
            row.author_action = AuthorAction.REVISE
            await self._record(row, session, participant, card.text, card)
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

    # ---- Presence ------------------------------------------------------------------------

    async def connected(self, session: Session, participant: Participant) -> None:
        participant.connected = True
        participant.disconnected_at = None
        if participant.away:
            participant.away = False
            await self._announce(session, participant, NoticeKind.BACK)

    async def disconnected(self, session: Session, participant: Participant) -> None:
        if self.hub.is_connected(participant.id):
            return  # A newer socket already replaced this one.
        participant.connected = False
        participant.disconnected_at = now()
        room = session.room_of(participant)
        if room is not None and participant.id in room.typing:
            await self._set_typing(session, room, participant, False)

    async def _sweep_presence(self, session: Session) -> None:
        cutoff = now() - AWAY_AFTER
        for participant in session.participants.values():
            gone = participant.disconnected_at
            if not participant.connected and not participant.away and gone and gone <= cutoff:
                participant.away = True
                await self._announce(session, participant, NoticeKind.LEFT)

    async def _announce(self, session: Session, participant: Participant, kind: NoticeKind) -> None:
        room = session.room_of(participant)
        if session.phase != Phase.ROUND or room is None:
            return
        notice = Notice(kind, participant.pseudonym, now())
        room.notices.append(notice)
        await self.hub.to_participants(
            room.participant_ids,
            PresenceUpdated(
                notice=views.notice_view(notice),
                members=room.members(session.participants),
                away=room.away(session.participants),
            ),
        )

    # ---- Typing --------------------------------------------------------------------------

    async def typing(self, session: Session, participant: Participant, active: bool) -> None:
        room = session.room_of(participant)
        if session.phase != Phase.ROUND or room is None:
            return
        # While a check runs or a card is open, the composer is locked: ignore stray signals.
        await self._set_typing(session, room, participant, active and not participant.busy)

    async def _set_typing(
        self, session: Session, room: Room, participant: Participant, active: bool
    ) -> None:
        was_typing = participant.id in room.typing
        if active:
            room.typing[participant.id] = now() + TYPING_TTL
        else:
            room.typing.pop(participant.id, None)
        if was_typing != active:
            await self._push_typing(session, room)

    async def _expire_typing(self, session: Session) -> None:
        current = now()
        for room in session.rooms.values():
            expired = [pid for pid, until in room.typing.items() if until <= current]
            for pid in expired:
                del room.typing[pid]
            if expired:
                await self._push_typing(session, room)

    async def _push_typing(self, session: Session, room: Room) -> None:
        await self.hub.to_participants(
            room.participant_ids,
            TypingUpdated(typing=room.typing_pseudonyms(session.participants)),
        )

    async def _send_revision(
        self, session: Session, participant: Participant, room: Room, client_id: str, text: str
    ) -> None:
        """A revision is checked again but never shows a second card (OVERVIEW rule 21)."""
        try:
            result = await self._check(session, room, participant, text)
            outcome = decide_outcome(
                result,
                threshold=self.threshold_for(result.verdict),
                assist_on=session.assist_on,
                revision=True,
            )
            row = self._row(session, room, 2, result, outcome)
            if session.phase != Phase.ROUND:
                row.author_action = AuthorAction.DROPPED_AT_ROUND_END
                await self._record(row, session, participant, text)
                return
            row.author_action = AuthorAction.POSTED
            row.posted = True
            await self._record(row, session, participant, text)
            await self._post(session, participant, room, client_id, text, self._heat_signal(result))
        finally:
            participant.busy = False

    async def _check(
        self, session: Session, room: Room, participant: Participant, text: str
    ) -> CheckResult:
        return await run_check(
            self.classifier,
            text,
            self.settings.latency_budget_s,
            self._thread(session, room, participant),
        )

    async def _coach(
        self,
        room: Room,
        participant: Participant,
        text: str,
        result: CheckResult,
        session: Session,
    ) -> tuple[Coaching | None, int, str | None]:
        """Arm B's explanation and rewrite, in the time the check left over."""
        left = self.settings.latency_budget_s - result.latency_ms / 1000
        started = time.perf_counter()

        def elapsed() -> int:
            return round((time.perf_counter() - started) * 1000)

        if left <= 0.1:
            return None, 0, "arm_b_timeout"
        cap = session.settings.char_cap if session.settings else 240
        try:
            coaching = await asyncio.wait_for(
                self.coach.coach(
                    text, result.verdict, self._thread(session, room, participant), cap
                ),
                timeout=left,
            )
        except TimeoutError:
            return None, elapsed(), "arm_b_timeout"
        except UnusableOutput as exc:
            return None, elapsed(), exc.reason
        except Exception as exc:  # noqa: BLE001 - any failure fails open.
            log.warning("coach error: %s", type(exc).__name__)  # Never the text.
            return None, elapsed(), "arm_b_error"
        if coaching.suggestion is not None:
            coaching = await self._screen_suggestion(
                session, room, participant, coaching, left - elapsed() / 1000
            )
        return coaching, elapsed(), None

    async def _screen_suggestion(
        self,
        session: Session,
        room: Room,
        participant: Participant,
        coaching: Coaching,
        left: float,
    ) -> Coaching:
        """The tool never offers a sentence it would flag itself. The rewrite goes through the
        same classifier, with the same context and thresholds; if it would get a card, or the
        check cannot finish in time, the explanation is shown without it."""
        withheld = dataclasses.replace(coaching, suggestion=None, status="self_flagged")
        if left <= 0.1:
            return withheld
        result = await run_check(
            self.classifier,
            coaching.suggestion or "",
            left,
            self._thread(session, room, participant),
        )
        verdict = result.verdict
        if result.failed_open or (
            verdict.flagged and verdict.confidence >= self.threshold_for(verdict)
        ):
            return withheld
        return coaching

    def _thread(self, session: Session, room: Room, participant: Participant) -> Thread | None:
        """The round's topic, and the room's last N posted messages, oldest first; fewer if
        the room is younger.

        Read from memory and sent to the classifier only: never stored, never logged.
        """
        n = self.settings.context_messages
        if n == 0:
            return None
        before = tuple(ContextLine(m.pseudonym, m.text) for m in room.messages[-n:])
        topic = session.settings.topic if session.settings else None
        return Thread(
            author=participant.pseudonym,
            before=before,
            topic=f"{topic.title}: {topic.proposition}" if topic else None,
        )

    async def _post(
        self,
        session: Session,
        participant: Participant,
        room: Room,
        client_id: str,
        text: str,
        flagged_signal: str | None = None,
    ) -> None:
        """Post a message. `flagged_signal` is set when it goes out still flagged: heat for
        the big screen's temperature."""
        message = Message(new_id(), client_id, participant.id, participant.pseudonym, text, now())
        room.messages.append(message)
        room.message_count += 1
        room.thermometer.posted(message.posted_at, flagged_signal)
        # The counter drops only when a message is actually posted (OVERVIEW rule 4).
        participant.figures.posted += 1
        # Store before announcing, so any message a phone has seen is already on record.
        if self.settings.store_messages:
            try:
                await self.recorder.store_message(
                    session.id, room.label, participant.pseudonym, text, message.posted_at
                )
            except Exception:
                # As with decision rows: storage failing never stops a message.
                log.exception("failed to store message")
        await self.hub.to_participants(
            room.participant_ids, MessagePosted(message=views.message_view(message))
        )
        await self.hub.to_participant(
            participant.id, BudgetUpdated(budget_left=session.budget_left(participant))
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
            threshold=self.threshold_for(result.verdict),
            latency_ms=result.latency_ms,
            backend=self.classifier.name,
            model=self.classifier.model,
            prompt_hash=self.classifier.prompt_hash,
            copy_hash=COPY_HASH,
            fail_reason=result.fail_reason,
            context_messages=self.settings.context_messages,
            context_sent=result.context_sent,
            prompt_tokens=result.prompt_tokens,
            store_participants=self.settings.store_participants,
            store_messages=self.settings.store_messages,
        )

    async def _record(
        self,
        row: DecisionRow,
        session: Session,
        participant: Participant,
        text: str,
        card: OpenCard | None = None,
    ) -> None:
        """Write the decision row. Text and Arm B's words go only to the debug feed, never
        to the row: the row has no field that could hold them."""
        # A failing database must never stop a message in front of the room.
        try:
            await self.recorder.record_decision(row)
        except Exception:
            log.exception("failed to record decision row")
        if self.settings.debug_console:
            await self._debug_check(session, participant, text, row, card)

    # ---- Debug feed (DEBUG_CONSOLE only; temporary, for testing) --------------------------

    async def _debug_check(
        self,
        session: Session,
        participant: Participant,
        text: str,
        row: DecisionRow,
        card: OpenCard | None = None,
    ) -> None:
        room = session.room_of(participant)
        check = DebugCheckView(
            at=now(),
            room_label=room.label if room else "",
            pseudonym=participant.pseudonym,
            text=text,
            check_number=row.check_number,
            outcome=row.outcome.value,
            route=row.route,
            move=row.move,
            line_id=row.line_id,
            confidence=row.confidence,
            threshold=row.threshold,
            latency_ms=row.latency_ms,
            fail_reason=row.fail_reason,
            author_action=row.author_action.value if row.author_action else None,
            contested=row.contested,
            context_sent=row.context_sent,
            prompt_tokens=row.prompt_tokens,
            condition=row.condition,
            generation_ms=row.generation_ms,
            explanation=card.explanation if card else None,
            suggestion=card.suggestion if card else None,
            suggestion_status=row.suggestion_status,
        )
        feed = self._debug_feeds.setdefault(session.id, [])
        feed.insert(0, check)
        del feed[DEBUG_FEED_SIZE:]
        await self.hub.to_facilitators(session.id, DebugCheckAdded(check=check))

    def debug_feed(self, session_id: str) -> list[DebugCheckView] | None:
        return self._debug_feeds.get(session_id, []) if self.settings.debug_console else None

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
            participant.id, views.room_state(session, participant, self.settings)
        )

    def _heat_signal(self, result: CheckResult) -> str | None:
        """The signal of a check the tool flagged over its threshold, whether or not a card
        was shown (assist off, a revision, Arm B's writer failing); None otherwise."""
        verdict = result.verdict
        if result.failed_open or not verdict.flagged:
            return None
        if verdict.confidence < self.threshold_for(verdict):
            return None
        return signal_of(verdict)

    async def _update_temperature(self, session: Session) -> None:
        """Heat fades with time, so the gauge is read on every tick, not only on a post.
        The screen hears about it only when the level changes."""
        changed = False
        for room in session.rooms.values():
            level = room.thermometer.read(now(), len(room.participant_ids))
            if level != room.temperature:
                room.temperature = level
                room.peak_temperature = rougher(room.peak_temperature, level)
                changed = True
        if not changed:
            return
        await self.hub.to_screens(
            session.id, views.screen_state(session, self._reveals.get(session.id))
        )

    def threshold_for(self, verdict: Verdict) -> float:
        """Each signal's own threshold: unsupported claims need more confidence than the rest."""
        if verdict.line_id == UNSUPPORTED:
            return self.settings.threshold_unsupported
        return self.settings.threshold

    def console_state(self, session: Session) -> ConsoleState:
        """The facilitator's snapshot of a session. Every console view is built here."""
        return views.console_state(
            session,
            self._reveals.get(session.id),
            self.round_defaults(),
            self.debug_feed(session.id),
        )

    def round_defaults(self) -> RoundDefaults:
        s = self.settings
        return RoundDefaults(
            round_minutes=s.default_round_minutes,
            char_cap=s.default_char_cap,
            messages_per_person=s.default_messages_per_person,
        )

    async def _push_overview(self, session: Session) -> None:
        reveal = self._reveals.get(session.id)
        await self.hub.to_facilitators(session.id, self.console_state(session))
        await self.hub.to_screens(session.id, views.screen_state(session, reveal))

    async def _run_clock(self, session: Session) -> None:
        try:
            while (remaining := session.remaining_seconds()) > 0:
                tick = ClockTick(remaining_seconds=remaining)
                await self.hub.to_participants(list(session.participants), tick)
                await self.hub.to_facilitators(session.id, tick)
                await self.hub.to_screens(session.id, tick)
                await self._expire_typing(session)
                await self._sweep_presence(session)
                await self._update_temperature(session)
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
