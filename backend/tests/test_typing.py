"""The "is writing…" signal: room-only, cleared on send, silent while a card is open."""

import json
from contextlib import ExitStack

from app.domain.models import Condition
from tests.test_session_flow import FLAGGED, connect, receive, setup_session


def start_round(client, staff_headers, stack):
    topic, session, tokens = setup_session(client, staff_headers, people=4)
    sockets = {t: connect(stack, client, t)[0] for t in tokens}
    client.post(
        f"/api/staff/sessions/{session['id']}/start",
        json={"topic_id": topic["id"], "arms": ["arm_a", "arm_b"]},
        headers=staff_headers,
    )
    for ws in sockets.values():
        receive(ws, "room_state")
    manager = client.app.state.manager
    rooms: dict[Condition, list[str]] = {Condition.ARM_A: [], Condition.ARM_B: []}
    for t in tokens:
        live, participant = manager.by_token(t)
        rooms[live.room_of(participant).condition].append(t)
    return manager, sockets, rooms


def test_typing_reaches_roommates_and_stops_on_send(client, staff_headers):
    with ExitStack() as stack:
        manager, sockets, rooms = start_round(client, staff_headers, stack)
        writer, reader = rooms[Condition.ARM_B]
        name = manager.by_token(writer)[1].pseudonym

        sockets[writer].send_text(json.dumps({"type": "typing", "active": True}))
        assert receive(sockets[reader], "typing_updated")["typing"] == [name]

        sockets[writer].send_text(
            json.dumps({"type": "send_message", "client_id": "a", "text": "A fair point."})
        )
        assert receive(sockets[reader], "typing_updated")["typing"] == []
        receive(sockets[reader], "message_posted")


def test_a_card_never_shows_as_typing(client, staff_headers):
    with ExitStack() as stack:
        manager, sockets, rooms = start_round(client, staff_headers, stack)
        author, _ = rooms[Condition.ARM_A]
        live, participant = manager.by_token(author)
        room = live.room_of(participant)

        sockets[author].send_text(json.dumps({"type": "typing", "active": True}))
        sockets[author].send_text(
            json.dumps({"type": "send_message", "client_id": "m", "text": FLAGGED})
        )
        receive(sockets[author], "card")
        assert participant.id not in room.typing

        # Typing signals while the card is open (e.g. revising) are ignored.
        sockets[author].send_text(json.dumps({"type": "typing", "active": True}))
        # Frames are handled in order: once this one is refused, the typing frame was processed.
        sockets[author].send_text(
            json.dumps({"type": "send_message", "client_id": "n", "text": "Another."})
        )
        assert receive(sockets[author], "error")["code"] == "busy"
        assert participant.id not in room.typing


def test_several_writers_are_listed_together(client, staff_headers):
    topic, session, tokens = setup_session(client, staff_headers, people=6)
    with ExitStack() as stack:
        sockets = {t: connect(stack, client, t)[0] for t in tokens}
        # One pair of rooms of three, so a room has two writers and a reader.
        client.post(
            f"/api/staff/sessions/{session['id']}/start",
            json={"topic_id": topic["id"], "arms": ["arm_a", "arm_b"]},
            headers=staff_headers,
        )
        for ws in sockets.values():
            receive(ws, "room_state")
        manager = client.app.state.manager
        _, first = manager.by_token(tokens[0])
        room = [t for t in tokens if manager.by_token(t)[1].room_id == first.room_id]
        a, b, reader = room
        name = {t: manager.by_token(t)[1].pseudonym for t in room}

        sockets[a].send_text(json.dumps({"type": "typing", "active": True}))
        assert receive(sockets[reader], "typing_updated")["typing"] == [name[a]]
        sockets[b].send_text(json.dumps({"type": "typing", "active": True}))
        assert receive(sockets[reader], "typing_updated")["typing"] == sorted([name[a], name[b]])

        # One stops; the other is still listed.
        sockets[a].send_text(json.dumps({"type": "typing", "active": False}))
        assert receive(sockets[reader], "typing_updated")["typing"] == [name[b]]
