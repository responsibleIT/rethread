"""WebSocket endpoints for the three surfaces.

Every socket's first frame is `join`, carrying its credential; nothing sensitive goes in the
URL. The first frame back is always a full snapshot.
"""

import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from pydantic import ValidationError

from app.auth.staff import verify_staff_token
from app.runtime import views
from app.runtime.manager import SessionError, SessionManager
from app.schemas.events import (
    CardDecision,
    Contest,
    Join,
    SendMessage,
    Typing,
    client_event_adapter,
)

log = logging.getLogger(__name__)
router = APIRouter()


def _manager(ws: WebSocket) -> SessionManager:
    return ws.app.state.manager


async def _receive_join(ws: WebSocket) -> Join | None:
    try:
        event = client_event_adapter.validate_json(await ws.receive_text())
    except (ValidationError, WebSocketDisconnect):
        return None
    return event if isinstance(event, Join) else None


@router.websocket("/ws/participant")
async def participant_socket(ws: WebSocket) -> None:
    await ws.accept()
    manager = _manager(ws)
    join = await _receive_join(ws)
    try:
        if join is None:
            raise SessionError("bad_join", "Expected a join frame")
        session, participant = manager.by_token(join.token)
    except SessionError:
        await ws.close(status.WS_1008_POLICY_VIOLATION)
        return

    manager.hub.attach_participant(participant.id, ws)
    try:
        await manager.connected(session, participant)
        await ws.send_text(
            views.room_state(session, participant, manager.settings).model_dump_json()
        )
        while True:
            raw = await ws.receive_text()
            try:
                event = client_event_adapter.validate_json(raw)
                match event:
                    case SendMessage(client_id=client_id, text=text):
                        await manager.send_message(session, participant, client_id, text)
                    case CardDecision(action=action, text=text):
                        await manager.decide(session, participant, action, text)
                    case Contest():
                        await manager.contest(session, participant)
                    case Typing(active=active):
                        await manager.typing(session, participant, active)
                    case _:
                        raise SessionError("unexpected", "Unexpected frame")
            except ValidationError:
                await manager.push_error(participant.id, SessionError("bad_frame", "Bad frame"))
            except SessionError as e:
                await manager.push_error(participant.id, e)
    except WebSocketDisconnect:
        pass
    finally:
        manager.hub.detach_participant(participant.id, ws)
        await manager.disconnected(session, participant)


@router.websocket("/ws/facilitator/{session_id}")
async def facilitator_socket(ws: WebSocket, session_id: str) -> None:
    """Read-only stream of console snapshots. Commands go through the REST API."""
    await ws.accept()
    manager = _manager(ws)
    join = await _receive_join(ws)
    try:
        if join is None or not verify_staff_token(join.token, manager.settings):
            raise SessionError("unauthorised", "Staff authentication required")
        session = manager.get(session_id)
    except SessionError:
        await ws.close(status.WS_1008_POLICY_VIOLATION)
        return

    manager.hub.attach_facilitator(session.id, ws)
    try:
        await ws.send_text(
            views.console_state(
                session, manager.reveal(session.id), manager.debug_feed(session.id)
            ).model_dump_json()
        )
        while True:
            await ws.receive_text()  # Ignored; keeps the socket open.
    except WebSocketDisconnect:
        pass
    finally:
        manager.hub.detach_facilitator(session.id, ws)


@router.websocket("/ws/screen/{join_code}")
async def screen_socket(ws: WebSocket, join_code: str) -> None:
    """The room screen: read-only, no interaction, pooled figures only."""
    await ws.accept()
    manager = _manager(ws)
    try:
        session = manager.by_code(join_code)
    except SessionError:
        await ws.close(status.WS_1008_POLICY_VIOLATION)
        return

    manager.hub.attach_screen(session.id, ws)
    try:
        await ws.send_text(
            views.screen_state(session, manager.reveal(session.id)).model_dump_json()
        )
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        manager.hub.detach_screen(session.id, ws)
