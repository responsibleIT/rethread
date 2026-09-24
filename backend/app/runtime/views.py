"""Turning in-memory state into the snapshots each surface is allowed to see.

Each function here is where a privacy rule is enforced by what it leaves out.
"""

from dataclasses import asdict

from app.db.recorder import PooledReveal
from app.domain.allocation import MIN_HEADCOUNT, max_pairs, propose_pairs
from app.domain.models import (
    Condition,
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
    MessageView,
    NoticeView,
    PersonalReveal,
    PooledRevealView,
    RoomCount,
    RoomState,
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


def card_view(card: OpenCard, threshold: float) -> CardView:
    line = card.line
    return CardView(
        client_id=card.client_id,
        text=card.text,
        span=card.verdict.span or "",
        route=line.route.value,
        headline=line.headline,
        body=line.body,
        move=card.verdict.move or "",
        confidence=card.verdict.confidence,
        threshold=threshold,
    )


def personal_reveal(session: Session, participant: Participant) -> PersonalReveal:
    room = session.room_of(participant)
    f = participant.figures
    return PersonalReveal(
        moderated=room is not None and room.condition == Condition.MODERATED,
        posted=f.posted,
        flagged=f.flagged,
        send_as_is=f.send_as_is,
        revised=f.revised,
        dont_send=f.dont_send,
        contested=f.contested,
    )


def pooled_view(reveal: PooledReveal | None) -> PooledRevealView | None:
    if reveal is None:
        return None
    return PooledRevealView(
        moderated=ConditionTotalsView(**asdict(reveal.moderated)),
        unmoderated=ConditionTotalsView(**asdict(reveal.unmoderated)),
    )


def room_state(session: Session, participant: Participant, threshold: float) -> RoomState:
    room = session.room_of(participant)
    settings = session.settings
    card = participant.card
    return RoomState(
        phase=session.phase.value,
        pseudonym=participant.pseudonym,
        members=room.members(session.participants) if room else [],
        away=room.away(session.participants) if room else [],
        headcount=len(session.participants),
        topic=topic_view(settings.topic if settings else None),
        remaining_seconds=session.remaining_seconds(),
        char_cap=settings.char_cap if settings else 0,
        budget_left=session.budget_left(participant),
        messages=[message_view(m) for m in room.messages] if room else [],
        # A reload never escapes a card: the open card comes back in the snapshot.
        card=card_view(card, threshold) if card else None,
        reveal=personal_reveal(session, participant) if session.phase == Phase.ENDED else None,
        typing=room.typing_pseudonyms(session.participants) if room else [],
        notices=[notice_view(n) for n in room.notices] if room else [],
    )


def console_state(session: Session, reveal: PooledReveal | None) -> ConsoleState:
    # Rooms are listed by label only: size and message count, never condition or flags.
    rooms = sorted(session.rooms.values(), key=lambda r: r.label)
    return ConsoleState(
        session_id=session.id,
        join_code=session.join_code,
        phase=session.phase.value,
        headcount=len(session.participants),
        proposed_pairs=propose_pairs(len(session.participants)),
        max_pairs=max_pairs(len(session.participants)),
        min_headcount=MIN_HEADCOUNT,
        topic=topic_view(session.settings.topic if session.settings else None),
        remaining_seconds=session.remaining_seconds(),
        assist_on=session.assist_on,
        rooms=[
            RoomCount(label=r.label, size=len(r.participant_ids), message_count=r.message_count)
            for r in rooms
        ],
        reveal=pooled_view(reveal),
    )


def screen_state(session: Session, reveal: PooledReveal | None) -> ScreenState:
    return ScreenState(
        phase=session.phase.value,
        join_code=session.join_code,
        headcount=len(session.participants),
        topic=topic_view(session.settings.topic if session.settings else None),
        remaining_seconds=session.remaining_seconds(),
        total_messages=session.total_messages,
        reveal=pooled_view(reveal),
    )
