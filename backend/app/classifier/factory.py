from typing import TYPE_CHECKING

from app.classifier.base import Classifier
from app.config import Settings

if TYPE_CHECKING:
    from app.classifier.coach import Coach


def build_classifier(settings: Settings) -> Classifier:
    """The one place that knows which backend is running."""
    match settings.classifier_backend:
        case "rule_based":
            from app.classifier.rule_based import RuleBasedClassifier

            return RuleBasedClassifier()
        case "scripted":
            from app.classifier.scripted import ScriptedClassifier

            return ScriptedClassifier()
        case "litellm":
            # Imported only when chosen: LiteLLM is slow to import and not needed otherwise.
            from app.classifier.llm import LiteLLMClassifier

            assert settings.rethread_proxy_key is not None  # Enforced by Settings.
            return LiteLLMClassifier(
                model=settings.llm_model,
                api_base=settings.llm_api_base,
                api_key=settings.rethread_proxy_key,
                timeout_s=settings.latency_budget_s,
                temperature=settings.llm_temperature,
                context_messages=settings.context_messages,
                json_mode=settings.llm_json_mode,
                prompt_cache=settings.llm_prompt_cache,
            )
    raise ValueError(f"Unknown classifier backend: {settings.classifier_backend}")


def build_coach(settings: Settings) -> "Coach":
    """Arm B's writer: the model when the model backend runs, a template otherwise."""
    from app.classifier.coach import LiteLLMCoach, TemplateCoach

    if settings.classifier_backend == "litellm":
        assert settings.rethread_proxy_key is not None
        return LiteLLMCoach(
            model=settings.llm_model,
            api_base=settings.llm_api_base,
            api_key=settings.rethread_proxy_key,
            temperature=settings.llm_temperature,
        )
    return TemplateCoach()
