"""Past sessions read back from the database, with and without stored messages."""

import json
from contextlib import ExitStack

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import create_app
from tests.test_session_flow import CLEAN, connect, receive, setup_session


def run_short_round(client, staff_headers) -> str:
    topic, session, tokens = setup_session(client, staff_headers, people=4)
    with ExitStack() as stack:
        sockets = [connect(stack, client, t)[0] for t in tokens]
        client.post(
            f"/api/staff/sessions/{session['id']}/start",
            json={"topic_id": topic["id"]},
            headers=staff_headers,
        )
        for i, ws in enumerate(sockets[:2]):
            ws.send_text(json.dumps({"type": "send_message", "client_id": f"c{i}", "text": CLEAN}))
            receive(ws, "message_posted")
        client.post(f"/api/staff/sessions/{session['id']}/end", headers=staff_headers)
    return session["id"]


@pytest.mark.parametrize("store", [True, False])
def test_history_after_the_session_leaves_memory(settings, staff_headers, store):
    settings = settings.model_copy(update={"store_participants": store, "store_messages": store})
    with TestClient(create_app(settings)) as client:
        session_id = run_short_round(client, staff_headers)
        # Closing forgets the live session; the record stays.
        client.delete(f"/api/staff/sessions/{session_id}", headers=staff_headers)
        assert client.get("/api/staff/sessions", headers=staff_headers).json() == []

        [summary] = client.get("/api/staff/history", headers=staff_headers).json()
        assert summary["status"] == "ended"
        assert summary["messages"] == 2 and summary["headcount"] == 4

        detail = client.get(f"/api/staff/history/{session_id}", headers=staff_headers).json()
        assert detail["stored_messages"] is store
        assert (
            detail["reveal"]["moderated"]["messages"] + detail["reveal"]["unmoderated"]["messages"]
            == 2
        )
        transcript = [m["text"] for room in detail["rooms"] for m in room["messages"]]
        assert transcript == ([CLEAN, CLEAN] if store else [])
        if store:
            assert {room["condition"] for room in detail["rooms"]} == {"moderated", "unmoderated"}
            assert all(len(room["participants"]) == 2 for room in detail["rooms"])


def test_history_marks_a_live_session(client, staff_headers):
    session = client.post("/api/staff/sessions", headers=staff_headers).json()
    [summary] = client.get("/api/staff/history", headers=staff_headers).json()
    assert summary["id"] == session["id"] and summary["status"] == "live"


def test_a_lobby_session_can_be_discarded(client, staff_headers):
    _, session, tokens = setup_session(client, staff_headers, people=1)
    with client.websocket_connect("/ws/participant") as ws:
        ws.send_text(json.dumps({"type": "join", "token": tokens[0]}))
        receive(ws, "room_state")
        assert (
            client.delete(f"/api/staff/sessions/{session['id']}", headers=staff_headers).status_code
            == 204
        )
        # The waiting phone is told the session is gone.
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_text()
        assert closed.value.code == 1008

    [summary] = client.get("/api/staff/history", headers=staff_headers).json()
    assert summary["status"] == "discarded"
    assert client.get(f"/api/join/{session['join_code']}").status_code == 404
