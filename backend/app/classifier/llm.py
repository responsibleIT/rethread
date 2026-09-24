"""The model backend: one message to the model through LiteLLM, one Verdict back.

Settings follow CLASSIFIER.md section 6. Temperature 0 by default, so the same message gets the
same verdict. A low max_tokens, because the answer is a small JSON object and a low ceiling caps the
worst case. The latency budget as the timeout. No streaming, since a partial verdict is useless.
"""

import logging

import litellm
from pydantic import SecretStr

from app.classifier.base import Verdict
from app.classifier.parse import parse_verdict
from app.classifier.prompt import PROMPT_HASH, SYSTEM_PROMPT

# Message text must never reach logs (OVERVIEW section 7). LiteLLM can log requests and
# responses when verbose, so keep it quiet regardless of how logging is configured elsewhere.
litellm.suppress_debug_info = True
for name in ("LiteLLM", "LiteLLM Router", "LiteLLM Proxy"):
    logging.getLogger(name).setLevel(logging.CRITICAL)

MAX_TOKENS = 200


class LiteLLMClassifier:
    name = "litellm"
    prompt_hash = PROMPT_HASH

    def __init__(
        self,
        *,
        model: str,
        api_base: str,
        api_key: SecretStr,
        timeout_s: float,
        temperature: float = 0.0,
        json_mode: bool = True,
    ):
        self.model = model
        self._api_base = api_base
        self._api_key = api_key
        self._timeout_s = timeout_s
        self.temperature = temperature
        self._json_mode = json_mode

    async def check(self, text: str) -> Verdict:
        extra = {"response_format": {"type": "json_object"}} if self._json_mode else {}
        try:
            response = await litellm.acompletion(
                model=self.model,
                api_base=self._api_base,
                api_key=self._api_key.get_secret_value(),
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": text},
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
        return parse_verdict(response.choices[0].message.content)
