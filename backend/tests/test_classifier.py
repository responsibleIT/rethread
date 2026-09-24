import pytest

from app.classifier.base import Route
from app.classifier.copy_set import LINES
from app.classifier.rule_based import RULES, RuleBasedClassifier
from app.classifier.scripted import ScriptedClassifier


@pytest.mark.parametrize(
    ("text", "route"),
    [
        ("You're an idiot if you believe that", Route.PERSON),
        ("Coming from you, that is rich", Route.PERSON),
        ("Either we ban cars or the city dies", Route.ARGUMENT),
        ("Next thing you know they will ban bikes too", Route.ARGUMENT),
    ],
)
async def test_rule_based_routes(text, route):
    verdict = await RuleBasedClassifier().check(text)
    assert verdict.flagged
    assert verdict.route == route
    assert verdict.span in text


async def test_rule_based_leaves_plain_disagreement_alone():
    verdict = await RuleBasedClassifier().check("I disagree: the data shows congestion fell.")
    assert not verdict.flagged


def test_every_rule_points_at_a_line_on_its_own_route():
    for rule in RULES:
        assert LINES[rule.line_id].route == rule.route


async def test_scripted_returns_the_authors_own_casing():
    text = "Honestly, EITHER WE BAN IT OR WE LOSE EVERYTHING."
    verdict = await ScriptedClassifier().check(text)
    assert verdict.flagged and verdict.span in text
    assert not (await ScriptedClassifier().check("A reasonable point.")).flagged
