"""One pass of a message through the classifier, with every failure turned into fail open.

Fail open (OVERVIEW rule 20): timeout, error, unusable output, or a span that is not the
author's own words all mean the message sends unflagged and the reason is recorded. A span
lifted from a context message is its own reason, span_from_context, because how often that
happens with context switched on is a finding in itself.
"""

import asyncio
import dataclasses
import logging
import time
from dataclasses import dataclass

from app.classifier.base import Classifier, Thread, Verdict
from app.classifier.copy_set import LINES, MISREPRESENTS, Line
from app.classifier.parse import UnusableOutput
from app.domain.decision import Outcome

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CheckResult:
    verdict: Verdict
    line: Line | None
    latency_ms: int
    fail_reason: str | None = None
    prompt_tokens: int | None = None
    context_sent: int = 0  # How many preceding messages went with this check.

    @property
    def failed_open(self) -> bool:
        return self.fail_reason is not None


# Characters a model tends to "straighten" when it copies a span back: phones type curly
# quotes and long dashes, models often return plain ones. One character for one, so a match
# in the plain version sits at the same place in the original.
_PLAIN = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "\u00a0": " "})


def author_span(span: str | None, text: str) -> str | None:
    """The span as the author wrote it: exact, or found after straightening quotes and
    dashes on both sides, in which case the author's own characters are returned."""
    if not span:
        return None
    if span in text:
        return span
    at = text.translate(_PLAIN).find(span.translate(_PLAIN))
    return text[at : at + len(span)] if at >= 0 else None


def _validate(verdict: Verdict, text: str, thread: Thread | None) -> tuple[Line | None, str | None]:
    """Return the copy line for a flagged verdict, or a reason it is unusable."""
    if not verdict.flagged:
        return None, None
    if author_span(verdict.span, text) is None:
        # A card must never describe words the author did not write.
        if thread and any(author_span(verdict.span, c.text) for c in thread.before):
            return None, "span_from_context"
        return None, "span_not_in_text"
    line = LINES.get(verdict.line_id or "")
    if line is None:
        return None, "unknown_line"
    if verdict.route is None or line.route != verdict.route:
        return None, "route_line_mismatch"
    if not 0.0 <= verdict.confidence <= 1.0:
        return None, "confidence_out_of_range"
    if line.id == MISREPRESENTS and not (thread and thread.before):
        # Misrepresenting someone needs what they said; with no context there is nothing.
        return None, "straw_man_without_context"
    return line, None


async def run_check(
    classifier: Classifier, text: str, budget_s: float, thread: Thread | None = None
) -> CheckResult:
    started = time.perf_counter()
    sent = len(thread.before) if thread else 0

    def elapsed() -> int:
        return round((time.perf_counter() - started) * 1000)

    try:
        verdict = await asyncio.wait_for(classifier.check(text, thread), timeout=budget_s)
    except TimeoutError:
        return CheckResult(Verdict.clean(), None, elapsed(), "timeout", context_sent=sent)
    except UnusableOutput as exc:
        return CheckResult(
            Verdict.clean(), None, elapsed(), exc.reason, exc.prompt_tokens, context_sent=sent
        )
    except Exception as exc:  # noqa: BLE001 - any classifier failure fails open.
        # Never log the message text: only the exception type.
        log.warning("classifier error: %s", type(exc).__name__)
        return CheckResult(Verdict.clean(), None, elapsed(), "error", context_sent=sent)

    tokens = verdict.prompt_tokens
    line, reason = _validate(verdict, text, thread)
    if reason:
        return CheckResult(Verdict.clean(), None, elapsed(), reason, tokens, sent)
    if verdict.flagged:
        # The card highlights the span in the author's text, so it must be their characters.
        verdict = dataclasses.replace(verdict, span=author_span(verdict.span, text))
    return CheckResult(verdict, line, elapsed(), None, tokens, sent)


def decide_outcome(
    result: CheckResult,
    *,
    threshold: float,
    assist_on: bool,
    revision: bool,
) -> Outcome:
    """What happens to one check. Only SHOWN puts a card on the author's phone."""
    if result.failed_open:
        return Outcome.FAILED_OPEN
    if not result.verdict.flagged:
        return Outcome.NO_FLAG
    if result.verdict.confidence < threshold:
        return Outcome.BELOW_THRESHOLD
    if revision:
        return Outcome.SUPPRESSED_REVISION  # One message must not nag twice.
    if not assist_on:
        return Outcome.SUPPRESSED_ASSIST_OFF
    return Outcome.SHOWN
