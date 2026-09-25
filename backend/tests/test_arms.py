"""The two arms, unsupported claims, and Arm B's writer."""

import asyncio
import json
import logging
from contextlib import ExitStack

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.classifier.base import Route, Verdict
from app.classifier.coach import Coaching, TemplateCoach, validate
from app.classifier.parse import UnusableOutput
from app.domain.models import Condition
from app.main import create_app
from tests.test_session_flow import FLAGGED, connect, receive, setup_session

UNSUPPORTED_TEXT = "All executives are weak."


def start_forced(client, staff_headers, stack, arm: str):
    """Four phones, every room in one arm; returns (manager, sockets, one author's token)."""
    topic, session, tokens = setup_session(client, staff_headers, people=4)
    sockets = {t: connect(stack, client, t)[0] for t in tokens}
    client.post(
        f"/api/staff/sessions/{session['id']}/start",
        json={"topic_id": topic["id"]},
        headers=staff_headers,
    )
    for ws in sockets.values():
        receive(ws, "room_state")
    manager = client.app.state.manager
    assert {r.condition for r in manager.get(session["id"]).rooms.values()} == {Condition(arm)}
    return manager, sockets, tokens[0], session


def rows(settings):
    engine = create_engine(settings.database_url.replace("+aiosqlite", ""))
    with engine.connect() as conn:
        return [dict(r) for r in conn.execute(text("SELECT * FROM decision_log")).mappings()]


# ---- Unsupported claims ------------------------------------------------------------------


@pytest.mark.parametrize(("threshold", "card"), [(0.80, True), (0.90, False)])
def test_unsupported_claims_have_their_own_threshold(settings, staff_headers, threshold, card):
    """The pattern backend scores this 0.82; the general threshold stays 0.75 throughout."""
    settings = settings.model_copy(
        update={"debug_force_arm": "arm_a", "threshold_unsupported": threshold}
    )
    with TestClient(create_app(settings)) as client, ExitStack() as stack:
        _, sockets, author, session = start_forced(client, staff_headers, stack, "arm_a")
        ws = sockets[author]
        ws.send_text(
            json.dumps({"type": "send_message", "client_id": "u", "text": UNSUPPORTED_TEXT})
        )
        frame = json.loads(ws.receive_text())
        while frame["type"] in ("clock_tick", "typing_updated", "presence"):
            frame = json.loads(ws.receive_text())
        if card:
            assert frame["type"] == "card"
            assert frame["card"]["signal"] == "unsupported"
            assert frame["card"]["body"] == "What is this based on?"
            assert frame["card"]["threshold"] == threshold
            # The row is written once the author decides.
            ws.send_text(json.dumps({"type": "card_decision", "action": "dont_send"}))
            ws.send_text(json.dumps({"type": "send_message", "client_id": "v", "text": ""}))
            receive(ws, "error")  # A later frame, handled after the decision.
        else:
            assert frame["type"] == "message_posted"
    [row] = rows(settings)
    assert row["line_id"] == "arg_unsupported" and row["threshold"] == threshold
    assert row["outcome"] == ("shown" if card else "below_threshold")


# ---- Arm B's writer ----------------------------------------------------------------------


def test_the_writers_output_is_checked():
    assert validate("Why.", "A fair rewrite.", "The original.", 240) == Coaching(
        "Why.", "A fair rewrite."
    )
    for explanation, suggestion in [
        ("", "A rewrite."),
        ("Why.", ""),
        ("Why.", "The original."),  # Identical to what the author wrote.
        ("Why.", "x" * 241),  # Over the character cap.
        ("x" * 301, "A rewrite."),
        (None, "A rewrite."),
    ]:
        with pytest.raises(UnusableOutput):
            validate(explanation, suggestion, "The original.", 240)


async def test_the_template_writer_suggests_something_different_that_fits():
    verdict = Verdict(
        True, Route.PERSON, "ad hominem", "You're an idiot", 0.9, "person_about_person"
    )
    coaching = await TemplateCoach().coach(FLAGGED, verdict, None, 240)
    assert coaching.suggestion != FLAGGED and "idiot" not in coaching.suggestion


class SlowCoach:
    name, prompt_hash = "slow", None

    async def coach(self, *args):
        await asyncio.sleep(5)


class BrokenCoach:
    name, prompt_hash = "broken", None

    async def coach(self, *args):
        raise UnusableOutput("arm_b_unusable")


@pytest.mark.parametrize(
    ("coach", "reason"), [(SlowCoach(), "arm_b_timeout"), (BrokenCoach(), "arm_b_unusable")]
)
def test_when_arm_b_cannot_write_there_is_no_card(settings, staff_headers, coach, reason):
    settings = settings.model_copy(update={"debug_force_arm": "arm_b", "latency_budget_s": 0.3})
    with TestClient(create_app(settings)) as client, ExitStack() as stack:
        manager, sockets, author, _ = start_forced(client, staff_headers, stack, "arm_b")
        manager.coach = coach
        ws = sockets[author]
        ws.send_text(json.dumps({"type": "send_message", "client_id": "x", "text": FLAGGED}))
        # No card: the message simply posts, as with any other failure.
        assert receive(ws, "message_posted")["message"]["text"] == FLAGGED
    [row] = rows(settings)
    assert row["outcome"] == "failed_open" and row["fail_reason"] == reason
    assert row["route"] == "person"  # The verdict is kept, so the rate can be read later.


def test_arm_b_words_never_reach_logs_or_rows(settings, staff_headers, caplog):
    caplog.set_level(logging.DEBUG)
    settings = settings.model_copy(update={"debug_force_arm": "arm_b"})
    with TestClient(create_app(settings)) as client, ExitStack() as stack:
        _, sockets, author, _ = start_forced(client, staff_headers, stack, "arm_b")
        ws = sockets[author]
        ws.send_text(json.dumps({"type": "send_message", "client_id": "y", "text": FLAGGED}))
        card = receive(ws, "card")["card"]
        ws.send_text(json.dumps({"type": "card_decision", "action": "dont_send"}))
    dump = json.dumps(rows(settings), default=str)
    for words in (card["explanation"], card["suggestion"]):
        assert words not in dump and words not in caplog.text


def test_only_arm_b_can_accept_a_suggestion(settings, staff_headers):
    settings = settings.model_copy(update={"debug_force_arm": "arm_a"})
    with TestClient(create_app(settings)) as client, ExitStack() as stack:
        _, sockets, author, _ = start_forced(client, staff_headers, stack, "arm_a")
        ws = sockets[author]
        ws.send_text(json.dumps({"type": "send_message", "client_id": "z", "text": FLAGGED}))
        receive(ws, "card")
        ws.send_text(json.dumps({"type": "card_decision", "action": "accept_suggestion"}))
        assert receive(ws, "error")["code"] == "no_suggestion"
