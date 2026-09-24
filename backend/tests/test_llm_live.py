"""Against the real proxy. Skipped unless RETHREAD_PROXY_KEY is set (and the proxy reachable)."""

import os

import pytest

from app.classifier.llm import LiteLLMClassifier
from app.config import Settings

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not os.environ.get("RETHREAD_PROXY_KEY"), reason="needs RETHREAD_PROXY_KEY and the proxy"
    ),
]


async def test_the_same_message_gets_the_same_verdict_twice():
    settings = Settings(classifier_backend="litellm")
    if settings.llm_temperature > 0:
        pytest.skip(
            f"LLM_TEMPERATURE={settings.llm_temperature}: verdicts are not expected to repeat. "
            "CLASSIFIER.md asks for temperature 0."
        )
    classifier = LiteLLMClassifier(
        model=settings.llm_model,
        api_base=settings.llm_api_base,
        api_key=settings.rethread_proxy_key,
        timeout_s=30,
        temperature=settings.llm_temperature,
        json_mode=settings.llm_json_mode,
    )
    text = "Or you ban them, or you accept that teachers spend half the lesson policing pockets."
    first = await classifier.check(text)
    second = await classifier.check(text)
    assert first == second
