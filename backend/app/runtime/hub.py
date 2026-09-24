"""Who is connected, and delivery of events to them. No session logic lives here."""

import contextlib
import logging

from fastapi import WebSocket, status
from pydantic import BaseModel

log = logging.getLogger(__name__)


class Hub:
    def __init__(self) -> None:
        self._participants: dict[str, WebSocket] = {}
        self._facilitators: dict[str, set[WebSocket]] = {}
        self._screens: dict[str, set[WebSocket]] = {}

    # ---- Registration --------------------------------------------------------------------

    def attach_participant(self, participant_id: str, ws: WebSocket) -> None:
        # A reconnect replaces the old socket; one phone, one socket.
        self._participants[participant_id] = ws

    def is_connected(self, participant_id: str) -> bool:
        return participant_id in self._participants

    def detach_participant(self, participant_id: str, ws: WebSocket) -> None:
        if self._participants.get(participant_id) is ws:
            del self._participants[participant_id]

    def attach_facilitator(self, session_id: str, ws: WebSocket) -> None:
        self._facilitators.setdefault(session_id, set()).add(ws)

    def detach_facilitator(self, session_id: str, ws: WebSocket) -> None:
        self._facilitators.get(session_id, set()).discard(ws)

    def attach_screen(self, session_id: str, ws: WebSocket) -> None:
        self._screens.setdefault(session_id, set()).add(ws)

    def detach_screen(self, session_id: str, ws: WebSocket) -> None:
        self._screens.get(session_id, set()).discard(ws)

    async def forget_session(self, session_id: str, participant_ids: list[str]) -> None:
        """Drop and close every socket of a session. Clients treat 1008 as "session gone"."""
        sockets = [self._participants.pop(pid, None) for pid in participant_ids]
        sockets += self._facilitators.pop(session_id, set())
        sockets += self._screens.pop(session_id, set())
        for ws in sockets:
            if ws is not None:
                with contextlib.suppress(Exception):  # Already closed.
                    await ws.close(status.WS_1008_POLICY_VIOLATION)

    # ---- Delivery ------------------------------------------------------------------------

    async def to_participant(self, participant_id: str, event: BaseModel) -> None:
        ws = self._participants.get(participant_id)
        if ws is not None:
            await self._send(ws, event.model_dump_json())

    async def to_participants(self, participant_ids: list[str], event: BaseModel) -> None:
        payload = event.model_dump_json()
        for pid in participant_ids:
            ws = self._participants.get(pid)
            if ws is not None:
                await self._send(ws, payload)

    async def to_facilitators(self, session_id: str, event: BaseModel) -> None:
        payload = event.model_dump_json()
        for ws in list(self._facilitators.get(session_id, ())):
            await self._send(ws, payload)

    async def to_screens(self, session_id: str, event: BaseModel) -> None:
        payload = event.model_dump_json()
        for ws in list(self._screens.get(session_id, ())):
            await self._send(ws, payload)

    @staticmethod
    async def _send(ws: WebSocket, payload: str) -> None:
        try:
            await ws.send_text(payload)
        except Exception:  # noqa: BLE001 - a dead socket is cleaned up by its own handler.
            log.debug("send to closed socket dropped")
