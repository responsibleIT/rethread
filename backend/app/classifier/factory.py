from app.classifier.base import Classifier
from app.config import Settings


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
            )
    raise ValueError(f"Unknown classifier backend: {settings.classifier_backend}")
