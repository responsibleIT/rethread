"""Replay a fixed list of messages, each with its preceding thread, at several context sizes.

    uv run python -m app.classifier.harness                  # N = 0 and 5
    uv run python -m app.classifier.harness --n 0 3 5 --csv out.csv
    uv run python -m app.classifier.harness --prompt v11        # a candidate prompt

One row per message per setting: flagged, target, confidence, line id, latency, prompt tokens
and whether the span was valid. The cases live in eval/context_cases.json and stay fixed, so
runs are comparable across prompt versions. Uses the model settings from .env; calls are given
a generous timeout so the real latency is measured, then compared with the budget.
"""

import argparse
import asyncio
import csv
import json
import statistics
import sys
from pathlib import Path

from pydantic import ValidationError

from app.classifier.base import ContextLine, Thread
from app.classifier.llm import LiteLLMClassifier
from app.classifier.prompt import PROMPT_VERSION, prompt_hash
from app.config import Settings
from app.domain.check import run_check

CASES = Path(__file__).resolve().parents[2] / "eval" / "context_cases.json"
SPAN_REASONS = {"span_not_in_text", "span_from_context"}
FIELDS = [
    "n",
    "case",
    "known_gap",
    "expect",
    "flagged",
    "target",
    "confidence",
    "line_id",
    "card",
    "correct",
    "latency_ms",
    "prompt_tokens",
    "span_valid",
    "fail_reason",
    "context_sent",
]


def thread_for(case: dict, n: int) -> Thread | None:
    if n == 0:
        return None
    before = tuple(ContextLine(p, t) for p, t in case["thread"][-n:])
    return Thread(author=case["author"], before=before, topic=case.get("topic"))


async def replay(settings: Settings, n: int, cases: list[dict], version: str) -> list[dict]:
    classifier = LiteLLMClassifier(
        model=settings.llm_model,
        api_base=settings.llm_api_base,
        api_key=settings.rethread_proxy_key,
        timeout_s=30,
        temperature=settings.llm_temperature,
        json_mode=settings.llm_json_mode,
        context_messages=n,
        prompt_cache=settings.llm_prompt_cache,
        prompt_version=version,
    )
    rows = []
    for case in cases:
        r = await run_check(classifier, case["message"], budget_s=30, thread=thread_for(case, n))
        v = r.verdict
        card = v.flagged and v.confidence >= settings.threshold
        got = v.route.value if card and v.route else "clean"
        rows.append(
            {
                "n": n,
                "case": case["id"],
                "known_gap": bool(case.get("known_gap")),
                "expect": case["expect"],
                "flagged": v.flagged,
                "target": v.route.value if v.route else "",
                "confidence": round(v.confidence, 2) if v.flagged else "",
                "line_id": v.line_id or "",
                "card": card,
                "correct": got == case["expect"],
                "latency_ms": r.latency_ms,
                "prompt_tokens": r.prompt_tokens if r.prompt_tokens is not None else "",
                "span_valid": r.fail_reason not in SPAN_REASONS,
                "fail_reason": r.fail_reason or "",
                "context_sent": r.context_sent,
            }
        )
    return rows


def summarise(rows: list[dict], n: int, budget: float, version: str) -> str:
    everything = [r for r in rows if r["n"] == n]
    gaps = [r for r in everything if r["known_gap"]]
    mine = [r for r in everything if not r["known_gap"]]
    lat = [r["latency_ms"] / 1000 for r in everything]
    tokens = [r["prompt_tokens"] for r in mine if r["prompt_tokens"] != ""]
    should_be_clean = [r for r in mine if r["expect"] == "clean"]
    should_flag = [r for r in mine if r["expect"] != "clean"]
    return (
        f"N={n} ({prompt_hash(n, version)}): "
        f"correct {sum(r['correct'] for r in mine)}/{len(mine)} · "
        f"cards on should-be-clean {sum(r['card'] for r in should_be_clean)}/{len(should_be_clean)}"
        f" · moves caught {sum(r['correct'] for r in should_flag)}/{len(should_flag)} · "
        f"span rejected {sum(not r['span_valid'] for r in mine)} · "
        f"latency median {statistics.median(lat):.2f}s, slowest {max(lat):.2f}s, "
        f"over {budget}s: {sum(t > budget for t in lat)} · "
        f"prompt tokens ~{round(statistics.mean(tokens)) if tokens else '?'} · "
        f"known gaps closed {sum(r['correct'] for r in gaps)}/{len(gaps)}"
    )


async def main(ns: list[int], out: str | None, budget: float, version: str) -> int:
    try:
        settings = Settings(classifier_backend="litellm")
    except ValidationError:
        print("Set RETHREAD_PROXY_KEY in .env at the project root to run the harness.")
        return 2
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    print(
        f"{settings.llm_model} · temperature {settings.llm_temperature} · "
        f"threshold {settings.threshold} · {len(cases)} cases\n"
    )
    rows = []
    for n in ns:
        rows += await replay(settings, n, cases, version)
    for r in rows:
        mark = "ok" if r["correct"] else ("gap" if r["known_gap"] else "--")
        detail = r["fail_reason"] or (
            f"{r['target']} {r['confidence']}" if r["flagged"] else "clean"
        )
        print(
            f"N={r['n']}  {mark}  {r['case']:24} expect {r['expect']:8} got {detail:24} "
            f"{r['latency_ms'] / 1000:.2f}s  {r['prompt_tokens']} tok"
        )
    print()
    for n in ns:
        print(summarise(rows, n, budget, version))
    if out:
        with open(out, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nrows written to {out}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--n", type=int, nargs="+", default=[0, 5])
    parser.add_argument("--csv", dest="out")
    parser.add_argument("--budget", type=float, default=2.5, help="Budget to compare against.")
    parser.add_argument("--prompt", default=PROMPT_VERSION, help="Prompt version to replay.")
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.n, args.out, args.budget, args.prompt)))
