import asyncio

import pytest

from app.classifier.base import Route, Verdict
from app.domain.check import CheckResult, decide_outcome, run_check
from app.domain.decision import Outcome


class Fixed:
    name, model, prompt_hash = "fixed", "fixed", None

    def __init__(self, verdict: Verdict | None = None, delay: float = 0, error: bool = False):
        self.verdict, self.delay, self.error = verdict, delay, error

    async def check(self, text: str, thread=None) -> Verdict:
        await asyncio.sleep(self.delay)
        if self.error:
            raise RuntimeError("boom")
        return self.verdict


def flag(
    span="idiot", line_id="person_about_person", route=Route.PERSON, confidence=0.9
) -> Verdict:
    return Verdict(True, route, "ad_hominem", span, confidence, line_id)


@pytest.mark.parametrize(
    ("classifier", "reason"),
    [
        (Fixed(flag(), delay=0.2), "timeout"),
        (Fixed(error=True), "error"),
        (Fixed(flag(span="a paraphrase")), "span_not_in_text"),
        (Fixed(flag(line_id="made.up")), "unknown_line"),
        (Fixed(flag(route=Route.ARGUMENT)), "route_line_mismatch"),
    ],
)
async def test_every_failure_fails_open(classifier, reason):
    result = await run_check(classifier, "what an idiot", budget_s=0.05)
    assert result.fail_reason == reason
    assert not result.verdict.flagged


async def test_valid_flag_passes_with_its_line():
    result = await run_check(Fixed(flag()), "what an idiot", budget_s=1)
    assert result.fail_reason is None
    assert result.line is not None and result.line.id == "person_about_person"


def _result(confidence=0.9) -> CheckResult:
    return CheckResult(flag(confidence=confidence), None, 1)


@pytest.mark.parametrize(
    ("result", "kwargs", "expected"),
    [
        (CheckResult(Verdict.clean(), None, 1, "timeout"), {}, Outcome.FAILED_OPEN),
        (CheckResult(Verdict.clean(), None, 1), {}, Outcome.NO_FLAG),
        (_result(0.5), {}, Outcome.BELOW_THRESHOLD),
        (_result(), {"revision": True}, Outcome.SUPPRESSED_REVISION),
        (_result(), {"moderated": False}, Outcome.SUPPRESSED_UNMODERATED),
        (_result(), {"assist_on": False}, Outcome.SUPPRESSED_ASSIST_OFF),
        (_result(), {}, Outcome.SHOWN),
    ],
)
def test_decide_outcome(result, kwargs, expected):
    args = {"threshold": 0.75, "moderated": True, "assist_on": True, "revision": False} | kwargs
    assert decide_outcome(result, **args) == expected
