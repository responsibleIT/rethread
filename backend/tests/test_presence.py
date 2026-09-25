"""Joined / left / back: announced to the room, with a grace period for dropped sockets."""

import json
from contextlib import ExitStack
from datetime import timedelta

import pytest

from app.runtime import manager as manager_module
from tests.test_session_flow import connect, receive, setup_session


def test_the_lobby_shows_how_many_are_here(client, staff_headers):
    _, session, tokens = setup_session(client, staff_headers, people=1)
    with client.websocket_connect("/ws/participant") as ws:
        ws.send_text(json.dumps({"type": "join", "token": tokens[0]}))
        assert receive(ws, "room_state")["headcount"] == 1
        client.post(f"/api/join/{session['join_code']}", json={"consent": True})
        assert receive(ws, "room_state")["headcount"] == 2


@pytest.fixture
def no_grace(monkeypatch):
    # Announce "left" on the next clock tick instead of after 45 seconds.
    monkeypatch.setattr(manager_module, "AWAY_AFTER", timedelta(0))


def test_leaving_and_coming_back_are_announced(client, staff_headers, no_grace):
    topic, session, tokens = setup_session(client, staff_headers, people=4)
    manager = client.app.state.manager
    with ExitStack() as stack:
        sockets = {t: connect(stack, client, t)[0] for t in tokens}
        client.post(
            f"/api/staff/sessions/{session['id']}/start",
            json={"topic_id": topic["id"], "arms": ["arm_a", "arm_b"]},
            headers=staff_headers,
        )
        for ws in sockets.values():
            receive(ws, "room_state")

        _, first = manager.by_token(tokens[0])
        leaver, stayer = [t for t in tokens if manager.by_token(t)[1].room_id == first.room_id]
        name = manager.by_token(leaver)[1].pseudonym

        sockets[leaver].close()
        left = receive(sockets[stayer], "presence")
        assert (left["notice"]["kind"], left["notice"]["pseudonym"]) == ("left", name)
        assert left["away"] == [name]

        _, state = connect(stack, client, leaver, phase="round")
        back = receive(sockets[stayer], "presence")
        assert back["notice"]["kind"] == "back" and back["away"] == []
        # The returning phone gets the whole story in its snapshot.
        assert [n["kind"] for n in state["notices"]] == ["left", "back"]


def test_a_short_drop_is_not_announced(client, staff_headers):
    topic, session, tokens = setup_session(client, staff_headers, people=4)
    manager = client.app.state.manager
    with ExitStack() as stack:
        sockets = {t: connect(stack, client, t)[0] for t in tokens}
        client.post(
            f"/api/staff/sessions/{session['id']}/start",
            json={"topic_id": topic["id"], "arms": ["arm_a", "arm_b"]},
            headers=staff_headers,
        )
        for ws in sockets.values():
            receive(ws, "room_state")
        sockets[tokens[0]].close()
        _, state = connect(stack, client, tokens[0], phase="round")
        _, participant = manager.by_token(tokens[0])
        assert state["notices"] == [] and not participant.away
