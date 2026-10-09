"""The model backend against a stand-in for the model: the contract in CLASSIFIER.md 2 and 7."""

import asyncio
import dataclasses
import json
from types import SimpleNamespace

import litellm
import pytest
from pydantic import SecretStr, ValidationError

from app.classifier.llm import LiteLLMClassifier
from app.config import Settings
from app.domain.check import run_check
from app.domain.decision import DecisionRow

MESSAGE = "Or you ban them, or you accept that teachers spend half the lesson policing pockets."
GOOD = {
    "fallacious": True,
    "target": "argument",
    "span": "Or you ban them, or you accept",
    "confidence": 0.86,
    "line_id": "arg_only_options",
    "type": "false dilemma",
}


def model_replies(monkeypatch, content=None, *, raises=None, delay=0.0):
    """Replace the network call; returns the list of calls made, for inspecting arguments."""
    calls = []

    async def fake_acompletion(**kwargs):
        calls.append(kwargs)
        await asyncio.sleep(delay)
        if raises:
            raise raises
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    monkeypatch.setattr(litellm, "acompletion", fake_acompletion)
    return calls


def classifier() -> LiteLLMClassifier:
    return LiteLLMClassifier(
        model="openai/test-model",
        api_base="https://proxy.invalid/v1",
        api_key=SecretStr("sk-test"),
        timeout_s=2.5,
    )


async def check(content=None, **kwargs):
    return await run_check(classifier(), MESSAGE, budget_s=kwargs.pop("budget_s", 1.0))


async def test_a_good_verdict_passes(monkeypatch):
    calls = model_replies(monkeypatch, json.dumps(GOOD))
    result = await check()
    assert result.fail_reason is None
    assert result.verdict.route == "argument" and result.line.id == "arg_only_options"
    # The call follows CLASSIFIER.md section 6.
    call = calls[0]
    assert call["temperature"] == 0 and call["max_tokens"] == 200 and call["stream"] is False
    assert call["response_format"] == {"type": "json_object"}
    assert call["messages"][1] == {"role": "user", "content": MESSAGE}


async def test_a_fenced_reply_is_still_read(monkeypatch):
    model_replies(monkeypatch, f"```json\n{json.dumps(GOOD)}\n```")
    assert (await check()).fail_reason is None


async def test_not_fallacious_is_a_clean_verdict(monkeypatch):
    clean = {k: None for k in GOOD} | {"fallacious": False, "confidence": 0.1}
    model_replies(monkeypatch, json.dumps(clean))
    result = await check()
    assert result.fail_reason is None and not result.verdict.flagged


@pytest.mark.parametrize(
    ("reply", "reason"),
    [
        ("Sure! This looks like a false dilemma.", "unparseable"),
        ("[1, 2, 3]", "unparseable"),
        (json.dumps({**GOOD, "fallacious": "yes"}), "bad_fallacious"),
        (json.dumps({**GOOD, "target": "the author"}), "bad_target"),
        (json.dumps({**GOOD, "confidence": "high"}), "bad_confidence"),
        (json.dumps({**GOOD, "span": "or you just accept it"}), "span_not_in_text"),
        (json.dumps({**GOOD, "span": "or you ban them"}), "span_not_in_text"),  # Case matters.
        (json.dumps({**GOOD, "line_id": "arg_something_new"}), "unknown_line"),
        (json.dumps({**GOOD, "line_id": "person_about_person"}), "route_line_mismatch"),
        (json.dumps({**GOOD, "confidence": 1.4}), "confidence_out_of_range"),
        (json.dumps({**GOOD, "type": "straw man"}), "straw_man"),
    ],
)
async def test_anything_off_contract_fails_open(monkeypatch, reply, reason):
    model_replies(monkeypatch, reply)
    result = await check()
    assert result.fail_reason == reason
    assert not result.verdict.flagged and result.line is None


async def test_a_span_with_straightened_quotes_still_matches(monkeypatch):
    """Seen on 2026-10-09: a phone typed "It’s", the model copied back "It's", and the card
    was lost as span_not_in_text. The card must still mark the author's own characters."""
    text = "It’s about choosing between freedom and equality — and we have to choose."
    span = "It's about choosing between freedom and equality - and we have to choose."
    model_replies(monkeypatch, json.dumps({**GOOD, "span": span}))
    result = await run_check(classifier(), text, budget_s=1.0)
    assert result.fail_reason is None and result.verdict.span == text


STRAW_MAN = {
    "fallacious": True,
    "target": "argument",
    "span": "So you want to scrap the army",
    "confidence": 0.84,
    "line_id": "arg_misrepresents",
    "type": "straw man",
}
STRAW_MAN_TEXT = "So you want to scrap the army and leave us defenceless."


async def test_straw_man_through_its_own_line_with_context_passes(monkeypatch):
    from app.classifier.base import ContextLine, Thread

    model_replies(monkeypatch, json.dumps(STRAW_MAN))
    thread = Thread("Crane", (ContextLine("Ibis", "We could spend a bit less on defence."),))
    result = await run_check(classifier(), STRAW_MAN_TEXT, budget_s=1.0, thread=thread)
    assert result.fail_reason is None and result.line.id == "arg_misrepresents"


async def test_straw_man_without_context_fails_open(monkeypatch):
    model_replies(monkeypatch, json.dumps(STRAW_MAN))
    result = await run_check(classifier(), STRAW_MAN_TEXT, budget_s=1.0)
    assert result.fail_reason == "straw_man_without_context" and not result.verdict.flagged


async def test_a_proxy_timeout_is_recorded_as_a_timeout(monkeypatch):
    model_replies(monkeypatch, raises=litellm.Timeout("slow", "openai/test-model", "openai"))
    assert (await check()).fail_reason == "timeout"


async def test_going_over_the_budget_is_recorded_as_a_timeout(monkeypatch):
    model_replies(monkeypatch, json.dumps(GOOD), delay=0.3)
    assert (await check(budget_s=0.05)).fail_reason == "timeout"


async def test_any_other_failure_is_recorded_as_an_error(monkeypatch):
    model_replies(monkeypatch, raises=ConnectionError("proxy unreachable"))
    assert (await check()).fail_reason == "error"


def test_a_decision_row_cannot_hold_message_text():
    fields = {f.name for f in dataclasses.fields(DecisionRow)}
    assert not fields & {"text", "message", "span", "pseudonym", "author_id", "participant_id"}
    with pytest.raises(TypeError):
        DecisionRow(text="You're an idiot")  # type: ignore[call-arg]


def test_the_model_backend_needs_a_key():
    with pytest.raises(ValidationError, match="RETHREAD_PROXY_KEY"):
        Settings(classifier_backend="litellm", rethread_proxy_key="")


def test_the_brief_s_variable_name_also_picks_the_backend(monkeypatch):
    monkeypatch.setenv("RETHREAD_BACKEND", "scripted")
    monkeypatch.delenv("CLASSIFIER_BACKEND", raising=False)
    assert Settings(_env_file=None).classifier_backend == "scripted"


def test_the_key_never_shows_in_output():
    settings = Settings(classifier_backend="litellm", rethread_proxy_key="sk-very-secret")
    assert "sk-very-secret" not in repr(settings)
    assert "sk-very-secret" not in settings.model_dump_json()


async def test_the_temperature_is_a_setting(monkeypatch):
    calls = model_replies(monkeypatch, json.dumps(GOOD))
    warm = LiteLLMClassifier(
        model="openai/test-model",
        api_base="https://proxy.invalid/v1",
        api_key=SecretStr("sk-test"),
        timeout_s=2.5,
        temperature=1.0,
    )
    await run_check(warm, MESSAGE, budget_s=1.0)
    assert calls[0]["temperature"] == 1.0


async def test_the_system_prompt_is_marked_cacheable(monkeypatch):
    calls = model_replies(monkeypatch, json.dumps(GOOD))
    await check()
    [block] = calls[0]["messages"][0]["content"]
    assert block["cache_control"] == {"type": "ephemeral"} and block["text"]


async def test_caching_can_be_switched_off(monkeypatch):
    calls = model_replies(monkeypatch, json.dumps(GOOD))
    plain = LiteLLMClassifier(
        model="openai/test-model",
        api_base="https://proxy.invalid/v1",
        api_key=SecretStr("sk-test"),
        timeout_s=2.5,
        prompt_cache=False,
    )
    await run_check(plain, MESSAGE, budget_s=1.0)
    assert isinstance(calls[0]["messages"][0]["content"], str)


async def test_reasoning_before_the_json_is_tolerated(monkeypatch):
    prose = "The message makes a causal claim that does not follow.\n\n" + json.dumps(GOOD)
    model_replies(monkeypatch, prose)
    assert (await check()).fail_reason is None


async def test_a_reply_cut_off_mid_json_fails_open(monkeypatch):
    model_replies(monkeypatch, 'Some reasoning first.\n\n{"fallacious": true, "target": "argu')
    assert (await check()).fail_reason == "unparseable"


async def test_the_writer_reads_its_json_after_prose(monkeypatch):
    """Seen on 2026-10-09: the writer explained itself before the JSON, and the card failed
    open as arm_b_unusable."""
    from app.classifier.base import Route, Verdict
    from app.classifier.coach import LiteLLMCoach

    reply = {"explanation": "This attacks the person, not the point.", "rewrite": None}
    model_replies(monkeypatch, "There is only a put-down here.\n\n" + json.dumps(reply))
    writer = LiteLLMCoach(
        model="openai/test-model", api_base="https://proxy.invalid/v1", api_key=SecretStr("k")
    )
    verdict = Verdict(
        flagged=True,
        route=Route.PERSON,
        move="ad hominem",
        span="you are too naive",
        confidence=0.78,
        line_id="person_about_person",
    )
    coaching = await writer.coach("you are too naive", verdict, None, 240)
    assert coaching.explanation == reply["explanation"] and coaching.status == "declined"
