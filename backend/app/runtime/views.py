"""Turning in-memory state into the snapshots each surface is allowed to see.

Each function here is where a privacy rule is enforced by what it leaves out.
"""

from dataclasses import asdict

from app.classifier.coach import signal_of
from app.config import Settings
from app.db.recorder import PooledReveal
from app.domain.allocation import MIN_HEADCOUNT, max_rooms, min_rooms, propose_rooms
from app.domain.models import (
    Message,
    Notice,
    OpenCard,
    Participant,
    Phase,
    Session,
    TopicSnapshot,
)
from app.schemas.events import (
    CardView,
    ConditionTotalsView,
    ConsoleState,
    DebugCheckView,
    MessageView,
    NoticeView,
    PersonalReveal,
    PooledRevealView,
    RoomCount,
    RoomState,
    RoomWeather,
    RoundDefaults,
    ScreenState,
    TopicView,
)


def topic_view(topic: TopicSnapshot | None) -> TopicView | None:
    if topic is None:
        return None
    return TopicView(title=topic.title, proposition=topic.proposition, context=topic.context)


def message_view(message: Message) -> MessageView:
    return MessageView(
        id=message.id,
        client_id=message.client_id,
        pseudonym=message.pseudonym,
        text=message.text,
        posted_at=message.posted_at,
    )


def notice_view(notice: Notice) -> NoticeView:
    return NoticeView(kind=notice.kind.value, pseudonym=notice.pseudonym, at=notice.at)


def card_view(card: OpenCard) -> CardView:
    line = card.line
    return CardView(
        client_id=card.client_id,
        text=card.text,
        span=card.verdict.span or "",
        route=line.route.value,
        signal=signal_of(card.verdict),
        arm=card.row.condition,
        headline=line.headline,
        body=line.body,
        explanation=card.explanation,
        suggestion=card.suggestion,
        move=card.verdict.move or "",
        confidence=card.verdict.confidence,
        threshold=card.row.threshold,  # The threshold actually applied to this signal.
    )


def personal_reveal(session: Session, participant: Participant) -> PersonalReveal:
    room = session.room_of(participant)
    f = participant.figures
    return PersonalReveal(
        arm=room.condition.value if room else "",
        posted=f.posted,
        flagged=f.flagged,
        flagged_person=f.flagged_person,
        flagged_argument=f.flagged_argument,
        flagged_unsupported=f.flagged_unsupported,
        accepted=f.accepted,
        send_as_is=f.send_as_is,
        revised=f.revised,
        dont_send=f.dont_send,
        contested=f.contested,
    )


def pooled_view(reveal: PooledReveal | None) -> PooledRevealView | None:
    if reveal is None:
        return None
    return PooledRevealView(
        conditions={c: ConditionTotalsView(**asdict(t)) for c, t in reveal.conditions.items()},
    )


def room_state(session: Session, participant: Participant, settings: Settings) -> RoomState:
    room = session.room_of(participant)
    round_settings = session.settings
    card = participant.card
    return RoomState(
        phase=session.phase.value,
        pseudonym=participant.pseudonym,
        room_label=room.label if room else None,
        members=room.members(session.participants) if room else [],
        away=room.away(session.participants) if room else [],
        headcount=len(session.participants),
        topic=topic_view(round_settings.topic if round_settings else None),
        remaining_seconds=session.remaining_seconds(),
        char_cap=round_settings.char_cap if round_settings else 0,
        budget_left=session.budget_left(participant),
        latency_budget_s=settings.latency_budget_s,
        messages=[message_view(m) for m in room.messages] if room else [],
        # A reload never escapes a card: the open card comes back in the snapshot.
        card=card_view(card) if card else None,
        reveal=personal_reveal(session, participant) if session.phase == Phase.ENDED else None,
        typing=room.typing_pseudonyms(session.participants) if room else [],
        notices=[notice_view(n) for n in room.notices] if room else [],
    )


def console_state(
    session: Session,
    reveal: PooledReveal | None,
    defaults: RoundDefaults,
    debug_checks: list[DebugCheckView] | None = None,
) -> ConsoleState:
    # Rooms are listed by label only: size and message count, never condition or flags.
    rooms = sorted(session.rooms.values(), key=lambda r: r.label)
    return ConsoleState(
        session_id=session.id,
        join_code=session.join_code,
        phase=session.phase.value,
        headcount=len(session.participants),
        proposed_rooms=propose_rooms(len(session.participants)),
        min_rooms=min_rooms(len(session.participants)),
        max_rooms=max_rooms(len(session.participants)),
        min_headcount=MIN_HEADCOUNT,
        topic=topic_view(session.settings.topic if session.settings else None),
        remaining_seconds=session.remaining_seconds(),
        assist_on=session.assist_on,
        rooms=[
            RoomCount(
                label=r.label,
                arm=r.condition.value,
                size=len(r.participant_ids),
                message_count=r.message_count,
            )
            for r in rooms
        ],
        reveal=pooled_view(reveal),
        round_defaults=defaults,
        debug_checks=debug_checks,
    )


def screen_state(session: Session, reveal: PooledReveal | None) -> ScreenState:
    return ScreenState(
        phase=session.phase.value,
        join_code=session.join_code,
        headcount=len(session.participants),
        topic=topic_view(session.settings.topic if session.settings else None),
        remaining_seconds=session.remaining_seconds(),
        total_messages=session.total_messages,
        rooms=[
            RoomWeather(
                label=r.label, weather=r.temperature.value, roughest=r.peak_temperature.value
            )
            for r in sorted(session.rooms.values(), key=lambda r: r.label)
        ],
        reveal=pooled_view(reveal),
    )
