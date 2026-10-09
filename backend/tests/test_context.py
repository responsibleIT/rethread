"""Thread context: what is sent, what never is, and how it is recorded."""

import json
import logging
from contextlib import ExitStack
from types import SimpleNamespace

import litellm
import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy import create_engine, text

from app.classifier.base import ContextLine, Thread
from app.classifier.llm import LiteLLMClassifier
from app.classifier.prompt import (
    CONTEXT_HEADER,
    JUDGE_HEADER,
    TOPIC_HEADER,
    prompt_hash,
    sends_topic,
    user_message,
)
from app.config import Settings
from app.domain.check import run_check
from tests.test_session_flow import connect, receive, setup_session

MESSAGE = "One nephew is not evidence."
BEFORE = (
    ContextLine("Plover", "My nephew's school banned them and the kids were calmer."),
    ContextLine("Kestrel", "So either phones are out, or we admit we have given up."),
)


def fake_model(monkeypatch, reply: dict | None = None):
    calls = []

    async def acompletion(**kwargs):
        calls.append(kwargs)
        content = json.dumps(reply or {"fallacious": False})
        message = SimpleNamespace(content=content)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)], usage=SimpleNamespace(prompt_tokens=2700)
        )

    monkeypatch.setattr(litellm, "acompletion", acompletion)
    return calls


def model(context_messages: int = 5) -> LiteLLMClassifier:
    return LiteLLMClassifier(
        model="openai/test",
        api_base="https://proxy.invalid/v1",
        api_key=SecretStr("sk-test"),
        timeout_s=2.5,
        context_messages=context_messages,
    )


# ---- What is sent ------------------------------------------------------------------------


def test_without_context_the_request_is_the_bare_message():
    assert user_message(MESSAGE, None) == MESSAGE
    # An empty thread (N > 0, nothing posted yet) sends exactly the same.
    assert user_message(MESSAGE, Thread(author="Vole", before=())) == MESSAGE


async def test_at_zero_the_model_receives_the_bare_message(monkeypatch):
    calls = fake_model(monkeypatch)
    await run_check(model(0), MESSAGE, budget_s=1.0, thread=None)
    assert calls[0]["messages"][1]["content"] == MESSAGE


def test_with_context_the_room_comes_first_then_the_message_to_judge():
    assert user_message(MESSAGE, Thread(author="Vole", before=BEFORE)) == "\n".join(
        [
            CONTEXT_HEADER,
            "Plover: My nephew's school banned them and the kids were calmer.",
            "Kestrel: So either phones are out, or we admit we have given up.",
            "",
            JUDGE_HEADER,
            "Vole: One nephew is not evidence.",
        ]
    )


def test_from_v12_the_topic_comes_first():
    thread = Thread(author="Quokka", before=BEFORE[:1], topic="Coffee: Stop serving coffee.")
    assert user_message("slavery tomorrow", thread, with_topic=True) == "\n".join(
        [
            TOPIC_HEADER,
            "Coffee: Stop serving coffee.",
            "",
            CONTEXT_HEADER,
            "Plover: My nephew's school banned them and the kids were calmer.",
            "",
            JUDGE_HEADER,
            "Quokka: slavery tomorrow",
        ]
    )
    # With nothing posted yet, the topic alone still frames the message.
    alone = Thread(author="Quokka", topic="Coffee: Stop serving coffee.")
    assert user_message("coffee today", alone, with_topic=True).startswith(TOPIC_HEADER)
    # Earlier prompts were never told about a topic block, so they never get one.
    assert user_message("coffee today", alone) == "coffee today"
    assert not sends_topic("v11") and sends_topic("v12")


def test_the_prompt_hash_tells_the_settings_apart():
    assert prompt_hash(0) != prompt_hash(5)
    assert model(0).prompt_hash == prompt_hash(0) and model(5).prompt_hash == prompt_hash(5)


def test_context_outside_zero_to_eight_is_refused_at_startup(monkeypatch):
    for bad in ("9", "-1"):
        monkeypatch.setenv("CONTEXT_MESSAGES", bad)
        with pytest.raises(ValidationError):
            Settings()
    monkeypatch.setenv("CONTEXT_MESSAGES", "0")
    assert Settings().context_messages == 0
    monkeypatch.delenv("CONTEXT_MESSAGES")
    assert Settings().context_messages == 5


# ---- The verdict stays about the message -----------------------------------------------


async def test_a_span_from_a_context_message_fails_open_with_its_own_reason(monkeypatch):
    fake_model(
        monkeypatch,
        {
            "fallacious": True,
            "target": "argument",
            "span": "either phones are out, or we admit we have given up",
            "confidence": 0.9,
            "line_id": "arg_only_options",
            "type": "false dilemma",
        },
    )
    result = await run_check(
        model(), MESSAGE, budget_s=1.0, thread=Thread(author="Vole", before=BEFORE)
    )
    assert result.fail_reason == "span_from_context"
    assert not result.verdict.flagged and result.context_sent == 2


async def test_prompt_tokens_are_recorded(monkeypatch):
    fake_model(monkeypatch)
    result = await run_check(model(), MESSAGE, budget_s=1.0)
    assert result.prompt_tokens == 2700


# ---- In a live room --------------------------------------------------------------------


def test_the_room_sends_what_exists_without_padding_and_nothing_leaks(
    client, staff_headers, settings, caplog
):
    """Rule-based backend: context is assembled and recorded even if this backend ignores it."""
    caplog.set_level(logging.DEBUG)
    topic, session, tokens = setup_session(client, staff_headers, people=4)
    manager = client.app.state.manager
    lines = ["Context line one, about phones.", "Context line two, about pockets."]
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
        a, b = [t for t in tokens if manager.by_token(t)[1].room_id == first.room_id]
        for i, line in enumerate([*lines, "A third message."]):
            ws = sockets[a if i % 2 == 0 else b]
            ws.send_text(json.dumps({"type": "send_message", "client_id": str(i), "text": line}))
            # Both phones see every post; wait for this one, not the other phone's last one.
            while receive(ws, "message_posted")["message"]["client_id"] != str(i):
                pass

    engine = create_engine(settings.database_url.replace("+aiosqlite", ""))
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT context_messages, context_sent FROM decision_log ORDER BY id")
        ).all()
        dump = json.dumps(
            [dict(r) for r in conn.execute(text("SELECT * FROM decision_log")).mappings()],
            default=str,
        )
    # Five asked for; the room had 0, then 1, then 2 earlier messages. No padding.
    assert rows == [(5, 0), (5, 1), (5, 2)]
    for line in lines:
        assert line not in dump
        assert line not in caplog.text


# ---- Against the real proxy ------------------------------------------------------------


@pytest.mark.live
@pytest.mark.skipif(not Settings().rethread_proxy_key, reason="needs RETHREAD_PROXY_KEY")
async def test_the_prompt_v4_examples_come_back_clean_with_context():
    """If either is flagged, the charitable reading paragraph is not doing its job."""
    from app.classifier.harness import CASES, replay
    from app.classifier.prompt import PROMPT_VERSION

    settings = Settings(classifier_backend="litellm")
    cases = [
        c
        for c in json.loads(CASES.read_text())["cases"]
        if c["id"] in ("prompt-example-nephew", "prompt-example-dilemma")
    ]
    rows = await replay(settings, 5, cases, PROMPT_VERSION)
    assert [r["flagged"] for r in rows] == [False, False], rows
