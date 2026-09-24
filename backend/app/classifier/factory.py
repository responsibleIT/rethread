from app.classifier.base import Classifier
from app.classifier.rule_based import RuleBasedClassifier
from app.classifier.scripted import ScriptedClassifier
from app.config import ClassifierBackend

_BACKENDS: dict[str, type] = {
    "rule_based": RuleBasedClassifier,
    "scripted": ScriptedClassifier,
}


def build_classifier(backend: ClassifierBackend) -> Classifier:
    try:
        return _BACKENDS[backend]()
    except KeyError:
        raise ValueError(f"Unknown classifier backend: {backend}") from None
