"""Application settings, read from the environment.

Anything that changes what participants see (threshold, classifier, copy set) is frozen
here, before the day. Settings the facilitator may change per session live on the session.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ClassifierBackend = Literal["scripted", "rule_based", "litellm"]

# One settings file for everything: .env at the repository root, next to compose.yaml. Docker
# reads it through compose; the backend run directly reads it here, wherever it is started from.
# Real environment variables always win over the file.
ROOT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore", populate_by_name=True)

    database_url: str = "sqlite+aiosqlite:///./rethread.db"

    # Frozen classifier configuration. One variable picks the backend; nothing upstream of the
    # factory knows which one is running.
    classifier_backend: ClassifierBackend = Field(
        default="rule_based",
        validation_alias=AliasChoices("CLASSIFIER_BACKEND", "RETHREAD_BACKEND"),
    )
    threshold: float = 0.75
    # Unsupported claims fire far more often than the other signals, so they need more
    # confidence before a card is shown (doc/meta/CLASSIFIER.md section 5).
    threshold_unsupported: float = Field(default=0.80, ge=0, le=1)
    latency_budget_s: float = 2.5
    # How many of the room's preceding messages go to the classifier as context. 0 sends none:
    # the fallback if context does not fit the budget, and the comparison run. Outside 0 to 8
    # the app refuses to start rather than clamping (doc/meta/CLASSIFIER.md section 3).
    context_messages: int = Field(default=5, ge=0, le=8)

    # The model backend (litellm). The key only ever comes from the environment.
    # Not Opus 4.8 as first planned: on the HvA proxy it refuses temperature 0 and ran over the
    # budget. See doc/meta/CLASSIFIER.md section 6.
    llm_model: str = "openai/claude-sonnet-4.6"
    llm_api_base: str = "https://llmproxy.hva.nl/v1"
    # 0 keeps verdicts repeatable (CLASSIFIER.md section 6). Some models on the proxy refuse 0;
    # a higher value lets them run, at the cost of the same message getting different verdicts.
    llm_temperature: float = 0.0
    llm_json_mode: bool = True
    # Mark the system prompt as cacheable, so repeated checks read it from the provider's cache
    # at a fraction of the cost. Measured through the HvA proxy; turn off if a model refuses it.
    llm_prompt_cache: bool = True  # Ask for response_format JSON; turn off if the proxy refuses it.
    rethread_proxy_key: SecretStr | None = None

    # Storage mode. Both default to false: an unset variable keeps nothing.
    store_participants: bool = False
    store_messages: bool = False

    # Per-round defaults. The facilitator can still change each one on the start form.
    default_round_minutes: float = Field(default=12, gt=0, le=60)
    default_char_cap: int = Field(default=240, ge=40, le=2000)
    default_messages_per_person: int = Field(default=8, ge=1, le=100)

    # Testing switches. Both break rules on purpose and must stay off in real sessions:
    # DEBUG_CONSOLE shows message text and classifier results in the facilitator console;
    # DEBUG_FORCE_ARM puts every room in one arm, to try one style on its own.
    debug_console: bool = False
    debug_force_arm: Literal["arm_a", "arm_b"] | None = None

    # Stand-in for Keycloak until staff auth is wired up. Unset means staff routes are closed.
    staff_token: str | None = None

    # Directory holding the built frontend, served in production. Unset in development.
    frontend_dist: str | None = None

    @field_validator("rethread_proxy_key", "debug_force_arm", mode="before")
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        return None if value == "" else value

    @model_validator(mode="after")
    def _messages_require_participants(self) -> "Settings":
        if self.store_messages and not self.store_participants:
            raise ValueError("STORE_MESSAGES requires STORE_PARTICIPANTS")
        return self

    @model_validator(mode="after")
    def _model_backend_needs_a_key(self) -> "Settings":
        # Refuse to start rather than fail open on every message: a session where the tool
        # silently never speaks looks exactly like one where it had nothing to say.
        if self.classifier_backend == "litellm" and self.rethread_proxy_key is None:
            raise ValueError("CLASSIFIER_BACKEND=litellm requires RETHREAD_PROXY_KEY")
        return self

    @property
    def storage_mode(self) -> str:
        if self.store_messages:
            return "participants_and_messages"
        if self.store_participants:
            return "participants"
        return "nothing"


@lru_cache
def get_settings() -> Settings:
    return Settings()
