"""A whole session through the real API and sockets: join, start, send, card, reveal."""

import json
from contextlib import ExitStack

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.domain.models import Condition
from app.main import create_app

FLAGGED = "You're an idiot if you believe that"
CLEAN = "Congestion charges worked in Stockholm."


def receive(ws, type_: str) -> dict:
    """Read frames until one of the given type arrives, skipping clock ticks and the like."""
    for _ in range(50):
        frame = json.loads(ws.receive_text())
        if frame["type"] == type_:
            return frame
    raise AssertionError(f"no {type_} frame")


def setup_session(client, staff_headers, people=4):
    topic = client.post(
        "/api/staff/topics",
        json={"title": "Cars", "proposition": "Ban cars from the centre", "context": "..."},
        headers=staff_headers,
    ).json()
    session = client.post("/api/staff/sessions", headers=staff_headers).json()
    tokens = []
    for _ in range(people):
        joined = client.post(f"/api/join/{session['join_code']}", json={"consent": True})
        assert joined.status_code == 201
        tokens.append(joined.json()["token"])
    return topic, session, tokens


def connect(stack: ExitStack, client, token, phase="lobby"):
    ws = stack.enter_context(client.websocket_connect("/ws/participant"))
    ws.send_text(json.dumps({"type": "join", "token": token}))
    state = receive(ws, "room_state")
    assert state["phase"] == phase
    return ws, state


def split_by_condition(client, session_id, tokens):
    manager = client.app.state.manager
    session = manager.get(session_id)
    by_condition = {Condition.ARM_A: [], Condition.ARM_B: []}
    for token in tokens:
        _, participant = manager.by_token(token)
        by_condition[session.room_of(participant).condition].append(token)
    return by_condition


def test_staff_routes_require_a_token(client):
    assert client.get("/api/staff/topics").status_code == 401


def test_join_requires_consent(client, staff_headers):
    session = client.post("/api/staff/sessions", headers=staff_headers).json()
    assert (
        client.post(f"/api/join/{session['join_code']}", json={"consent": False}).status_code == 400
    )


def test_full_round(client, staff_headers, settings):
    with ExitStack() as stack:
        _run_full_round(stack, client, staff_headers, settings)


def _run_full_round(stack, client, staff_headers, settings):
    topic, session, tokens = setup_session(client, staff_headers)
    sockets = {token: connect(stack, client, token)[0] for token in tokens}

    started = client.post(
        f"/api/staff/sessions/{session['id']}/start",
        json={"topic_id": topic["id"], "round_seconds": 60, "arms": ["arm_a", "arm_b"]},
        headers=staff_headers,
    )
    assert started.status_code == 200
    # The console sees room sizes and counts, never conditions.
    assert "condition" not in json.dumps(started.json())
    for ws in sockets.values():
        state = receive(ws, "room_state")
        assert state["phase"] == "round"
        # Two rooms of two: each phone knows its own room's members, for @mentions.
        assert len(state["members"]) == 2 and state["pseudonym"] in state["members"]
        # Each phone knows its room number, as on the big screen; never its arm.
        assert state["room_label"] in ("1", "2") and "arm" not in state
        assert state["latency_budget_s"] == settings.latency_budget_s

    groups = split_by_condition(client, session["id"], tokens)
    plain, conversational = groups[Condition.ARM_A][0], groups[Condition.ARM_B][0]

    # Arm B: the card explains itself and offers a rewrite; the author takes it in one tap.
    wb = sockets[conversational]
    wb.send_text(json.dumps({"type": "send_message", "client_id": "b1", "text": FLAGGED}))
    card_b = receive(wb, "card")["card"]
    assert card_b["arm"] == "arm_b" and card_b["signal"] == "person"
    assert card_b["explanation"] and card_b["suggestion"] and card_b["suggestion"] != FLAGGED
    suggestion = card_b["suggestion"]
    wb.send_text(json.dumps({"type": "card_decision", "action": "accept_suggestion"}))
    posted_b = receive(wb, "message_posted")["message"]
    assert posted_b["client_id"] == "b1" and posted_b["text"] == suggestion
    assert receive(wb, "budget_updated")["budget_left"] == settings.default_messages_per_person - 1

    # Arm A: one fixed line, on the author's phone only, with the span in their own words.
    ws = sockets[plain]
    ws.send_text(json.dumps({"type": "send_message", "client_id": "m1", "text": FLAGGED}))
    card = receive(ws, "card")["card"]
    assert card["route"] == "person" and card["span"] in FLAGGED
    # Arm A never suggests wording (OVERVIEW rule 3).
    assert card["arm"] == "arm_a" and card["explanation"] is None and card["suggestion"] is None

    # A reload does not escape the card.
    ws, state = connect(stack, client, plain, phase="round")
    assert state["card"]["client_id"] == "m1"

    # Contest, then revise into something still flagged: it posts, with no second card.
    ws.send_text(json.dumps({"type": "contest"}))
    ws.send_text(
        json.dumps({"type": "card_decision", "action": "revise", "text": "You're naive, " + CLEAN})
    )
    posted = receive(ws, "message_posted")["message"]
    assert posted["client_id"] == "m1" and posted["text"].startswith("You're naive")

    # A second message; the author sends it as is.
    ws.send_text(json.dumps({"type": "send_message", "client_id": "m2", "text": FLAGGED}))
    receive(ws, "card")
    ws.send_text(json.dumps({"type": "card_decision", "action": "send_as_is"}))
    assert receive(ws, "message_posted")["message"]["client_id"] == "m2"

    # Heat for the big screen: m1's revision and m2 went out still flagged; b1's rewrite did not.
    rooms = client.app.state.manager.get(session["id"]).rooms.values()
    assert sorted(w for r in rooms for _, w in r.thermometer.flags) == [1.0, 1.0]

    # A third message left open when the round ends: dropped.
    ws.send_text(json.dumps({"type": "send_message", "client_id": "m3", "text": FLAGGED}))
    receive(ws, "card")

    assert (
        client.post(f"/api/staff/sessions/{session['id']}/end", headers=staff_headers).status_code
        == 204
    )
    personal = receive(ws, "round_ended")["reveal"]
    assert personal == {
        "arm": "arm_a",
        "posted": 2,
        "flagged": 3,
        "flagged_person": 3,
        "flagged_argument": 0,
        "flagged_unsupported": 0,
        "accepted": 0,
        "send_as_is": 1,
        "revised": 1,
        "dont_send": 0,
        "contested": 1,
    }
    other = receive(wb, "round_ended")["reveal"]
    assert other["arm"] == "arm_b" and other["flagged"] == 1 and other["accepted"] == 1

    reveal = client.get(f"/api/staff/sessions/{session['id']}", headers=staff_headers).json()[
        "reveal"
    ]["conditions"]
    assert set(reveal) == {"arm_a", "arm_b"}
    a, b = reveal["arm_a"], reveal["arm_b"]
    assert (a["messages"], a["shown"], a["dropped"]) == (2, 3, 1)
    assert (a["wanted_person"], a["wanted_argument"], a["wanted_unsupported"]) == (3, 0, 0)
    assert (b["messages"], b["shown"], b["accepted"], b["wanted_person"]) == (1, 1, 1, 1)

    # The decision log holds no text and nothing about who.
    engine = create_engine(settings.database_url.replace("+aiosqlite", ""))
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT * FROM decision_log")).mappings().all()
        assert len(rows) == 6  # b1 + its recheck, m1 + its revision, m2, m3.
        dump = json.dumps([dict(r) for r in rows], default=str)
        assert "idiot" not in dump and "naive" not in dump
        # Arm B's rewrite is shown and discarded, never stored.
        assert suggestion not in dump
        assert {r["author_action"] for r in rows} >= {"accepted_suggestion", "revise"}
        assert conn.execute(text("SELECT count(*) FROM stored_messages")).scalar() == 0


def test_one_person_cannot_start(client, staff_headers):
    topic, session, _ = setup_session(client, staff_headers, people=1)
    started = client.post(
        f"/api/staff/sessions/{session['id']}/start",
        json={"topic_id": topic["id"]},
        headers=staff_headers,
    )
    assert started.status_code == 409


def test_two_people_make_one_room(client, staff_headers):
    topic, session, _ = setup_session(client, staff_headers, people=2)
    started = client.post(
        f"/api/staff/sessions/{session['id']}/start",
        json={"topic_id": topic["id"]},
        headers=staff_headers,
    ).json()
    assert [(r["size"], r["arm"]) for r in started["rooms"]] == [(2, "arm_a")]


def test_the_facilitator_chooses_each_rooms_arm(client, staff_headers):
    topic, session, _ = setup_session(client, staff_headers, people=5)
    started = client.post(
        f"/api/staff/sessions/{session['id']}/start",
        json={"topic_id": topic["id"], "arms": ["arm_b", "arm_b"]},
        headers=staff_headers,
    ).json()
    # Numbered, so the letters A and B only ever mean the arm.
    assert [(r["label"], r["arm"]) for r in started["rooms"]] == [("1", "arm_b"), ("2", "arm_b")]
    assert sorted(r["size"] for r in started["rooms"]) == [2, 3]


def test_eight_people_make_two_rooms_of_four(client, staff_headers):
    topic, session, _ = setup_session(client, staff_headers, people=8)
    lobby = client.get(f"/api/staff/sessions/{session['id']}", headers=staff_headers).json()
    assert (lobby["proposed_rooms"], lobby["min_rooms"], lobby["max_rooms"]) == (2, 2, 4)
    started = client.post(
        f"/api/staff/sessions/{session['id']}/start",
        json={"topic_id": topic["id"]},
        headers=staff_headers,
    ).json()
    assert [(r["size"], r["arm"]) for r in started["rooms"]] == [(4, "arm_a"), (4, "arm_b")]


def test_rooms_above_five_people_are_refused(client, staff_headers):
    topic, session, _ = setup_session(client, staff_headers, people=8)
    started = client.post(
        f"/api/staff/sessions/{session['id']}/start",
        json={"topic_id": topic["id"], "arms": ["arm_a"]},
        headers=staff_headers,
    )
    assert started.status_code == 409


def test_rooms_below_two_people_are_refused(client, staff_headers):
    topic, session, _ = setup_session(client, staff_headers, people=5)
    started = client.post(
        f"/api/staff/sessions/{session['id']}/start",
        json={"topic_id": topic["id"], "arms": ["arm_a", "arm_b", "arm_a"]},
        headers=staff_headers,
    )
    assert started.status_code == 409


def test_a_late_joiner_appears_in_the_room_members(client, staff_headers):
    topic, session, tokens = setup_session(client, staff_headers, people=4)
    with ExitStack() as stack:
        sockets = {t: connect(stack, client, t)[0] for t in tokens}
        client.post(
            f"/api/staff/sessions/{session['id']}/start",
            json={"topic_id": topic["id"], "arms": ["arm_a", "arm_b"]},
            headers=staff_headers,
        )
        for ws in sockets.values():
            receive(ws, "room_state")

        late = client.post(f"/api/join/{session['join_code']}", json={"consent": True}).json()
        manager = client.app.state.manager
        _, newcomer = manager.by_token(late["token"])
        roommates = [t for t in tokens if manager.by_token(t)[1].room_id == newcomer.room_id]

        assert len(roommates) == 2
        for token in roommates:
            presence = receive(sockets[token], "presence")
            assert presence["notice"]["kind"] == "joined"
            assert presence["notice"]["pseudonym"] == late["pseudonym"]
            assert late["pseudonym"] in presence["members"] and len(presence["members"]) == 3


def test_a_sub_threshold_flag_shows_no_card(client, staff_headers):
    """ "because of this" scores 0.55 in the rule set, under the 0.75 threshold."""
    topic, session, tokens = setup_session(client, staff_headers, people=4)
    with ExitStack() as stack:
        sockets = {t: connect(stack, client, t)[0] for t in tokens}
        client.post(
            f"/api/staff/sessions/{session['id']}/start",
            json={"topic_id": topic["id"], "arms": ["arm_a", "arm_b"]},
            headers=staff_headers,
        )
        for ws in sockets.values():
            receive(ws, "room_state")
        author = split_by_condition(client, session["id"], tokens)[Condition.ARM_A][0]
        ws = sockets[author]
        ws.send_text(
            json.dumps(
                {"type": "send_message", "client_id": "s", "text": "Prices rose because of this."}
            )
        )
        # The next thing the author gets about this message is the post, never a card.
        frame = json.loads(ws.receive_text())
        while frame["type"] in ("clock_tick", "typing_updated"):
            frame = json.loads(ws.receive_text())
        assert frame["type"] == "message_posted"


def test_the_reveal_splits_flags_by_route(client, staff_headers):
    topic, session, tokens = setup_session(client, staff_headers, people=4)
    with ExitStack() as stack:
        sockets = {t: connect(stack, client, t)[0] for t in tokens}
        client.post(
            f"/api/staff/sessions/{session['id']}/start",
            json={"topic_id": topic["id"], "arms": ["arm_a", "arm_b"]},
            headers=staff_headers,
        )
        for ws in sockets.values():
            receive(ws, "room_state")
        author = split_by_condition(client, session["id"], tokens)[Condition.ARM_A][0]
        ws = sockets[author]
        for client_id, text in (("p", FLAGGED), ("a", "Either we ban cars or the city dies.")):
            ws.send_text(json.dumps({"type": "send_message", "client_id": client_id, "text": text}))
            receive(ws, "card")
            ws.send_text(json.dumps({"type": "card_decision", "action": "send_as_is"}))
            receive(ws, "message_posted")

        client.post(f"/api/staff/sessions/{session['id']}/end", headers=staff_headers)
        personal = receive(ws, "round_ended")["reveal"]
        assert (personal["flagged_person"], personal["flagged_argument"]) == (1, 1)
        pooled = client.get(f"/api/staff/sessions/{session['id']}", headers=staff_headers).json()
        arm_a = pooled["reveal"]["conditions"]["arm_a"]
        assert (arm_a["wanted_person"], arm_a["wanted_argument"]) == (1, 1)


def test_round_defaults_come_from_the_settings(settings, staff_headers):
    settings = settings.model_copy(
        update={
            "default_round_minutes": 6,
            "default_char_cap": 300,
            "default_messages_per_person": 5,
        }
    )
    with TestClient(create_app(settings)) as client:
        topic, session, _ = setup_session(client, staff_headers, people=4)
        lobby = client.get(f"/api/staff/sessions/{session['id']}", headers=staff_headers).json()
        assert lobby["round_defaults"] == {
            "round_minutes": 6,
            "char_cap": 300,
            "messages_per_person": 5,
        }
        # A start that leaves them out gets the defaults; anything given still wins.
        client.post(
            f"/api/staff/sessions/{session['id']}/start",
            json={"topic_id": topic["id"], "char_cap": 200},
            headers=staff_headers,
        )
        live = client.app.state.manager.get(session["id"]).settings
        assert (live.round_seconds, live.char_cap, live.messages_per_person) == (360, 200, 5)
