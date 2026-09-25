"""A labelled set of real messages, to judge prompt versions on data they were not fitted to.

    uv run python -m app.classifier.labelling export            # write the sheet to label
    uv run python -m app.classifier.labelling score --prompts v9 v10

`export` reads the messages stored in development sessions (STORE_MESSAGES) and writes
eval/private/labelling.csv: one row per message, with the room's earlier messages as context,
and empty columns to fill in: flag (yes/no), kind (person/argument/unsupported), note. The
tool's own verdict is left out on purpose, so it cannot steer whoever labels.

`score` runs prompt versions over the labelled rows and compares them with the labels. It
prints row numbers, never message text.

The sheet holds participants' messages. eval/private/ is ignored by git; keep it that way.
"""

import argparse
import asyncio
import csv
import sys
from collections import defaultdict
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select

from app.classifier.base import ContextLine, Thread
from app.classifier.coach import signal_of
from app.classifier.llm import LiteLLMClassifier
from app.config import Settings
from app.db.engine import make_engine, make_sessionmaker
from app.db.tables import StoredMessage
from app.domain.check import run_check

SHEET = Path(__file__).resolve().parents[2] / "eval" / "private" / "labelling.csv"
COLUMNS = ["row", "date", "context", "author", "message", "flag", "kind", "note"]
CONTEXT = 5

# Posted by the developer's own test scripts, not by people: left out of the sheet.
SCRIPTED = {
    "Cats are easier in a small flat.",
    "Dogs get you outside every day.",
    "Both are fine, honestly.",
    "A fair point.",
    "Fine.",
    "Either we ban cars or the city dies",
    "Context line one, about phones.",
    "Context line two, about pockets.",
    "A third message.",
    "I think the warm-up works well.",
    "Agreed, short and clear.",
    "Let's try the real topic next.",
}


async def export(settings: Settings) -> int:
    engine = make_engine(settings.database_url)
    async with make_sessionmaker(engine)() as db:
        messages = (
            await db.scalars(
                select(StoredMessage).order_by(
                    StoredMessage.session_id, StoredMessage.room_label, StoredMessage.posted_at
                )
            )
        ).all()
    await engine.dispose()

    rooms: dict[tuple[str, str], list[StoredMessage]] = defaultdict(list)
    rows = []
    for m in messages:
        earlier = rooms[(m.session_id, m.room_label)]
        if m.text not in SCRIPTED and not m.text.startswith("Congestion charges"):
            context = "\n".join(f"{e.pseudonym}: {e.text}" for e in earlier[-CONTEXT:])
            rows.append([m.posted_at.date().isoformat(), context, m.pseudonym, m.text])
        earlier.append(m)

    SHEET.parent.mkdir(parents=True, exist_ok=True)
    with SHEET.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        for i, row in enumerate(rows, start=1):
            writer.writerow([i, *row, "", "", ""])
    print(f"{len(rows)} messages written to {SHEET}")
    print("Fill in 'flag' (yes/no) and, for yes, 'kind' (person/argument/unsupported).")
    return 0


def read_labelled() -> list[dict]:
    with SHEET.open(newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["flag"].strip().lower() in ("yes", "no")]
    return rows


def thread_of(row: dict) -> Thread | None:
    before = []
    for line in row["context"].splitlines():
        name, _, text = line.partition(": ")
        if text:
            before.append(ContextLine(name, text))
    return Thread(row["author"], tuple(before)) if before else None


async def score(settings: Settings, versions: list[str]) -> int:
    rows = read_labelled()
    if not rows:
        print(f"No labelled rows in {SHEET} yet (flag must be yes or no).")
        return 1
    print(f"{len(rows)} labelled rows · {settings.llm_model} · context {CONTEXT}\n")
    for version in versions:
        classifier = LiteLLMClassifier(
            model=settings.llm_model,
            api_base=settings.llm_api_base,
            api_key=settings.rethread_proxy_key,
            timeout_s=30,
            temperature=settings.llm_temperature,
            json_mode=settings.llm_json_mode,
            context_messages=CONTEXT,
            prompt_cache=settings.llm_prompt_cache,
            prompt_version=version,
        )
        hits = false_alarms = misses = right_kind = both = 0
        wrong = []
        for row in rows:
            result = await run_check(classifier, row["message"], 30, thread_of(row))
            v = result.verdict
            threshold = (
                settings.threshold_unsupported
                if v.line_id == "arg_unsupported"
                else settings.threshold
            )
            card = v.flagged and v.confidence >= threshold
            should = row["flag"].strip().lower() == "yes"
            if card and should:
                hits += 1
                if row["kind"].strip():
                    both += 1
                    right_kind += signal_of(v) == row["kind"].strip().lower()
            elif card:
                false_alarms += 1
                wrong.append(f"{row['row']}(false alarm)")
            elif should:
                misses += 1
                wrong.append(f"{row['row']}(missed)")
        agree = len(rows) - false_alarms - misses
        flagged_by_people = hits + misses
        print(
            f"{version}: agrees on {agree}/{len(rows)} · caught {hits}/{flagged_by_people} of "
            f"the flags people gave · false alarms {false_alarms} · "
            f"right kind {right_kind}/{both}"
        )
        print(f"   disagreements: {', '.join(wrong) or 'none'}\n")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("export")
    scoring = sub.add_parser("score")
    scoring.add_argument("--prompts", nargs="+", default=["v9"])
    args = parser.parse_args()
    try:
        settings = Settings(classifier_backend="litellm") if args.command == "score" else Settings()
    except ValidationError:
        print("Set RETHREAD_PROXY_KEY in .env at the project root to score.")
        sys.exit(2)
    job = export(settings) if args.command == "export" else score(settings, args.prompts)
    sys.exit(asyncio.run(job))
