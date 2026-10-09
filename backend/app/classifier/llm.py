"""The model backend: one message to the model through LiteLLM, one Verdict back.

Settings follow CLASSIFIER.md section 6. Temperature 0 by default, so the same message gets the
same verdict. A low max_tokens, because the answer is a small JSON object and a low ceiling caps the
worst case. The latency budget as the timeout. No streaming, since a partial verdict is useless.
"""

import dataclasses
import logging

import litellm
from pydantic import SecretStr

from app.classifier.base import Thread, Verdict
from app.classifier.parse import UnusableOutput, parse_verdict
from app.classifier.prompt import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    load_prompt,
    prompt_hash,
    sends_topic,
    user_message,
)

# Message text must never reach logs (OVERVIEW section 7). LiteLLM can log requests and
# responses when verbose, so keep it quiet regardless of how logging is configured elsewhere.
litellm.suppress_debug_info = True
for name in ("LiteLLM", "LiteLLM Router", "LiteLLM Proxy"):
    logging.getLogger(name).setLevel(logging.CRITICAL)

MAX_TOKENS = 200


class LiteLLMClassifier:
    name = "litellm"

    def __init__(
        self,
        *,
        model: str,
        api_base: str,
        api_key: SecretStr,
        timeout_s: float,
        temperature: float = 0.0,
        json_mode: bool = True,
        context_messages: int = 0,
        prompt_cache: bool = True,
        prompt_version: str = PROMPT_VERSION,
    ):
        self.model = model
        self._api_base = api_base
        self._api_key = api_key
        self._timeout_s = timeout_s
        self.temperature = temperature
        # How many preceding messages this configuration sends; part of the prompt hash.
        self.context_messages = context_messages
        self._prompt_cache = prompt_cache
        # The app always runs PROMPT_VERSION; other versions are for comparisons (labelling).
        self._system_prompt = (
            SYSTEM_PROMPT if prompt_version == PROMPT_VERSION else load_prompt(prompt_version)
        )
        self.prompt_hash = prompt_hash(context_messages, prompt_version)
        self._with_topic = sends_topic(prompt_version)
        self._json_mode = json_mode

    def _system(self) -> str | list[dict]:
        """The system prompt, marked cacheable when caching is on. It is identical on every
        check, so after the first call it is read from the cache instead of processed again."""
        if not self._prompt_cache:
            return self._system_prompt
        return [
            {"type": "text", "text": self._system_prompt, "cache_control": {"type": "ephemeral"}}
        ]

    async def check(self, text: str, thread: Thread | None = None) -> Verdict:
        extra = {"response_format": {"type": "json_object"}} if self._json_mode else {}
        try:
            response = await litellm.acompletion(
                model=self.model,
                api_base=self._api_base,
                api_key=self._api_key.get_secret_value(),
                messages=[
                    {"role": "system", "content": self._system()},
                    {"role": "user", "content": user_message(text, thread, self._with_topic)},
                ],
                temperature=self.temperature,
                max_tokens=MAX_TOKENS,
                timeout=self._timeout_s,
                stream=False,
                **extra,
            )
        except litellm.Timeout:
            # Recorded as a timeout, not as an error (CLASSIFIER.md section 7).
            raise TimeoutError from None
        usage = getattr(response, "usage", None)
        tokens = getattr(usage, "prompt_tokens", None)
        try:
            verdict = parse_verdict(response.choices[0].message.content)
        except UnusableOutput as exc:
            exc.prompt_tokens = tokens
            raise
        return dataclasses.replace(verdict, prompt_tokens=tokens)
