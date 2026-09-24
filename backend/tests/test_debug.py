"""The testing switches: off by default, and doing what they say when on."""

import json
from contextlib import ExitStack

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.conftest import STAFF
from tests.test_session_flow import FLAGGED, connect, receive, setup_session


def test_both_switches_are_off_by_default():
    settings = Settings(_env_file=None)
    assert settings.debug_console is False and settings.debug_all_moderated is False


def test_without_the_switch_the_console_never_sees_text(client, staff_headers):
    topic, session, tokens = setup_session(client, staff_headers, people=4)
    with ExitStack() as stack:
        sockets = [connect(stack, client, t)[0] for t in tokens]
        state = client.post(
            f"/api/staff/sessions/{session['id']}/start",
            json={"topic_id": topic["id"]},
            headers=staff_headers,
        ).json()
        assert state["debug_checks"] is None
        for ws in sockets:
            receive(ws, "room_state")
        sockets[0].send_text(
            json.dumps({"type": "send_message", "client_id": "x", "text": "Fine."})
        )
        receive(sockets[0], "message_posted")
        console = client.get(f"/api/staff/sessions/{session['id']}", headers=staff_headers).json()
        assert console["debug_checks"] is None and "Fine." not in json.dumps(console)


def test_debug_mode_moderates_every_room_and_feeds_the_console(settings, staff_headers):
    settings = settings.model_copy(update={"debug_console": True, "debug_all_moderated": True})
    with TestClient(create_app(settings)) as client, ExitStack() as stack:
        topic, session, tokens = setup_session(client, staff_headers, people=4)
        sockets = [connect(stack, client, t)[0] for t in tokens]
        client.post(
            f"/api/staff/sessions/{session['id']}/start",
            json={"topic_id": topic["id"]},
            headers=staff_headers,
        )
        live = client.app.state.manager.get(session["id"])
        assert {room.condition for room in live.rooms.values()} == {"moderated"}
        for ws in sockets:
            receive(ws, "room_state")

        console = stack.enter_context(client.websocket_connect(f"/ws/facilitator/{session['id']}"))
        console.send_text(json.dumps({"type": "join", "token": STAFF}))
        receive(console, "console_state")

        # Every phone can get a card now.
        sockets[3].send_text(
            json.dumps({"type": "send_message", "client_id": "m", "text": FLAGGED})
        )
        receive(sockets[3], "card")
        sockets[3].send_text(json.dumps({"type": "card_decision", "action": "dont_send"}))

        check = receive(console, "debug_check")["check"]
        assert check["text"] == FLAGGED
        assert check["outcome"] == "shown" and check["route"] == "person"
        assert check["author_action"] == "dont_send"

        config = client.get("/api/staff/config", headers=staff_headers).json()
        assert config["debug_console"] and config["debug_all_moderated"]
