"""Application settings, read from the environment.

Anything that changes what participants see (threshold, classifier, copy set) is frozen
here, before the day. Settings the facilitator may change per session live on the session.
"""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ClassifierBackend = Literal["scripted", "rule_based"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./rethread.db"

    # Frozen classifier configuration.
    classifier_backend: ClassifierBackend = "rule_based"
    threshold: float = 0.75
    latency_budget_s: float = 2.5

    # Storage mode. Both default to false: an unset variable keeps nothing.
    store_participants: bool = False
    store_messages: bool = False

    # Stand-in for Keycloak until staff auth is wired up. Unset means staff routes are closed.
    staff_token: str | None = None

    # Directory holding the built frontend, served in production. Unset in development.
    frontend_dist: str | None = None

    @model_validator(mode="after")
    def _messages_require_participants(self) -> "Settings":
        if self.store_messages and not self.store_participants:
            raise ValueError("STORE_MESSAGES requires STORE_PARTICIPANTS")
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
