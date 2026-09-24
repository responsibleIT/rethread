"""Probe the model proxy before relying on it (CLASSIFIER.md section 6).

Run from a network that can reach the proxy, with RETHREAD_PROXY_KEY set:

    uv run python -m app.classifier.probe            # 20 checks
    uv run python -m app.classifier.probe --runs 50

It answers the open questions: which models the proxy exposes, whether the configured one is
among them, whether JSON mode is honoured, and the real round trip. Read the slowest line, not
the median: the budget has to hold for the worst message in a round.
"""

import argparse
import asyncio
import statistics
import sys

import httpx
import litellm
from pydantic import ValidationError

from app.classifier.llm import LiteLLMClassifier
from app.config import Settings
from app.domain.check import run_check

# The prompt's own worked examples: known answers, and no participant text involved.
SAMPLES = [
    "Or you ban them, or you accept that teachers spend half the lesson policing pockets.",
    "Anyone arguing for a ban has clearly never actually taught a class.",
    "That is one school. You cannot build a national policy on what you happened to notice.",
    "Honestly this whole debate is exhausting and I think the ban people are just wrong.",
    "Enforcement is the whole problem. Who collect thirty phone every morning, and who get "
    "blamed when one go missing?",
]
EXPECTED = [True, True, False, False, False]


def list_models(settings: Settings) -> list[str]:
    key = settings.rethread_proxy_key.get_secret_value()
    response = httpx.get(
        f"{settings.llm_api_base.rstrip('/')}/models",
        headers={"Authorization": f"Bearer {key}"},
        timeout=10,
    )
    response.raise_for_status()
    return sorted(m["id"] for m in response.json().get("data", []))


async def accepts(settings: Settings, **params) -> bool:
    """Does the proxy accept this parameter for the configured model? Tested one at a time."""
    try:
        await litellm.acompletion(
            model=settings.llm_model,
            api_base=settings.llm_api_base,
            api_key=settings.rethread_proxy_key.get_secret_value(),
            messages=[{"role": "user", "content": 'Reply with the JSON object {"ok": true}.'}],
            max_tokens=20,
            **params,
        )
        return True
    except litellm.BadRequestError:
        return False


async def main(runs: int) -> int:
    try:
        settings = Settings(classifier_backend="litellm")
    except ValidationError:
        print("Set RETHREAD_PROXY_KEY (in the environment or backend/.env) to probe the proxy.")
        return 2
    print(f"proxy   {settings.llm_api_base}")
    print(f"model   {settings.llm_model}")
    print(f"budget  {settings.latency_budget_s}s\n")

    try:
        models = list_models(settings)
        bare = settings.llm_model.removeprefix("openai/")
        print(f"models on the proxy ({len(models)}): {', '.join(models) or '(none listed)'}")
        print(f"configured model listed: {'yes' if bare in models else 'NO'}\n")
    except httpx.HTTPError as exc:
        print(f"could not list models: {type(exc).__name__}: {exc}\n")

    print(f"temperature {settings.llm_temperature}")
    deterministic = await accepts(settings, temperature=settings.llm_temperature)
    honoured = await accepts(settings, response_format={"type": "json_object"})
    print(
        f"temperature {settings.llm_temperature} accepted: "
        + (
            "yes"
            if deterministic
            else "NO, every check will fail open; change model or temperature"
        )
    )
    print(f"JSON mode accepted: {'yes' if honoured else 'NO, set LLM_JSON_MODE=false'}\n")
    if not deterministic:
        return 1

    classifier = LiteLLMClassifier(
        model=settings.llm_model,
        api_base=settings.llm_api_base,
        api_key=settings.rethread_proxy_key,
        # Generous here, so the probe measures the real latency instead of cutting it off.
        timeout_s=30,
        temperature=settings.llm_temperature,
        json_mode=honoured,
    )
    latencies, outcomes = [], []
    verdicts: dict[int, list[str]] = {}
    for i in range(runs):
        text = SAMPLES[i % len(SAMPLES)]
        result = await run_check(classifier, text, budget_s=30)
        latencies.append(result.latency_ms / 1000)
        verdict = result.fail_reason or ("flag" if result.verdict.flagged else "clean")
        expected = "flag" if EXPECTED[i % len(SAMPLES)] else "clean"
        outcomes.append(verdict == expected)
        verdicts.setdefault(i % len(SAMPLES), []).append(verdict)
        mark = "" if verdict == expected else f"  (expected {expected})"
        print(f"{i + 1:3d}  {latencies[-1]:6.2f}s  {verdict}{mark}")

    budget = settings.latency_budget_s
    over = sum(t > budget for t in latencies)
    print(
        f"\nslowest {max(latencies):.2f}s · median {statistics.median(latencies):.2f}s · "
        f"fastest {min(latencies):.2f}s"
    )
    print(f"over the {budget}s budget: {over} of {runs}")
    print(f"answers matching the prompt's examples: {sum(outcomes)} of {runs}")
    # At temperature above 0 the same message can get different verdicts. Count it.
    repeated = {k: v for k, v in verdicts.items() if len(v) > 1}
    steady = sum(len(set(v)) == 1 for v in repeated.values())
    if repeated:
        print(f"messages with the same verdict every time: {steady} of {len(repeated)}")
    return 0 if over == 0 and steady == len(repeated) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=20)
    sys.exit(asyncio.run(main(parser.parse_args().runs)))
