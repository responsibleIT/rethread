"""Load test: simulated participants in one real session, against a running server.

Run from the laptop, so the test goes through the internet, TLS and nginx like a phone would:

    uv run python -m app.loadtest --url https://rethreadapp.nl --people 30 --minutes 4

It asks for the staff token (or reads LOADTEST_STAFF_TOKEN). Then it creates a session,
joins everyone, starts a round with the first topic in the library, and lets each person
send a message now and then until the time is up or their budget is spent. Some messages are
meant to be flagged; a card is answered like a person would, after a short pause. At the
end it prints what people waited for, and, with DEBUG_CONSOLE on, what the model did.

To fill a session you already opened instead, and start it yourself from the console:

    uv run python -m app.loadtest --url https://rethreadapp.nl --join HATG2A

The bots join, wait in the lobby until the round starts, chat until it ends, and report what
they waited for. No staff token is needed. --flagged and --as-is make them rougher, to see
the weather change.

The session is real: it is in the history afterwards, with its decision rows (and messages,
if the server stores them). Run it before the real sessions, not between them.
"""

import argparse
import asyncio
import getpass
import json
import os
import random
import statistics
import sys
import time
import uuid
from collections import Counter
from dataclasses import dataclass, field

import httpx
from websockets.asyncio.client import connect

# Topic-agnostic lines, so they work with whatever topic is first in the library.
CLEAN = [
    "I think the costs matter more than people admit here.",
    "What would this look like in a small town rather than a big city?",
    "Fair point, but who pays for it in the end?",
    "I changed my mind a bit after reading the last few messages.",
    "The trial elsewhere seemed to work, at least for the first year.",
    "Can we separate the short-term effects from the long-term ones?",
    "I agree with the goal, I'm less sure about the method.",
    "My neighbours would probably see it very differently.",
    "That's a good example, I hadn't thought of it that way.",
    "Maybe a middle ground: start small and evaluate after a year.",
]
FLAGGED = [
    "You're an idiot if you believe that.",
    "Only a complete fool would argue for this.",
    "Everyone knows this never works, it's obvious.",
    "People like you are the reason nothing changes.",
    "Either we do it my way or we might as well give up entirely.",
    "Studies prove I'm right, so there's nothing to discuss.",
]
FLAGGED_SHARE = 0.3
REPLY_TIMEOUT_S = 30


@dataclass
class Stats:
    posted_s: list[float] = field(default_factory=list)  # Send to own message on screen.
    card_s: list[float] = field(default_factory=list)  # Send to card.
    after_card_s: list[float] = field(default_factory=list)  # Decision to message on screen.
    decisions: Counter = field(default_factory=Counter)
    errors: Counter = field(default_factory=Counter)
    timeouts: int = 0
    dropped_sockets: int = 0


class Bot:
    def __init__(
        self,
        base: str,
        token: str,
        stats: Stats,
        gaps: tuple[float, float],
        flagged: float = FLAGGED_SHARE,
        as_is: float | None = None,
    ):
        self.flagged, self.as_is = flagged, as_is
        self.url = base.replace("https://", "wss://").replace("http://", "ws://")
        self.token, self.stats, self.gaps = token, stats, gaps
        self.members: tuple[str, ...] = ()
        self.seen: set[str] = set()
        self.budget = 1
        self.round_started = asyncio.Event()
        self.round_ended = asyncio.Event()
        self.pending: dict[str, asyncio.Future] = {}

    async def run(self, ready: asyncio.Event) -> None:
        try:
            async with connect(f"{self.url}/ws/participant", open_timeout=20) as ws:
                await ws.send(json.dumps({"type": "join", "token": self.token}))
                reader = asyncio.create_task(self._read(ws))
                ready.set()
                await self.round_started.wait()
                await self._chat(ws)
                await self.round_ended.wait()
                reader.cancel()
        except Exception as e:
            self.stats.dropped_sockets += 1
            print(f"  socket failed: {type(e).__name__}: {e}", file=sys.stderr)
            ready.set()

    async def _read(self, ws) -> None:
        async for raw in ws:
            frame = json.loads(raw)
            kind = frame["type"]
            if kind == "room_state":
                self.members = tuple(frame["members"])
                self.budget = frame["budget_left"]
                self.seen.update(m["id"] for m in frame["messages"])
                if frame["phase"] == "round":
                    self.round_started.set()
                elif frame["phase"] == "ended":
                    self._end()
            elif kind == "message_posted":
                message = frame["message"]
                self.seen.add(message["id"])
                self._resolve(message["client_id"], ("posted", message))
            elif kind == "card":
                self._resolve(frame["card"]["client_id"], ("card", frame["card"]))
            elif kind == "budget_updated":
                self.budget = frame["budget_left"]
            elif kind == "error":
                self.stats.errors[frame["code"]] += 1
                for future in self.pending.values():
                    if not future.done():
                        future.set_result(("error", frame))
            elif kind == "round_ended":
                self._end()

    def _end(self) -> None:
        self.round_ended.set()
        for future in self.pending.values():
            if not future.done():
                future.set_result(("ended", None))

    def _resolve(self, client_id: str, value) -> None:
        future = self.pending.get(client_id)
        if future is not None and not future.done():
            future.set_result(value)

    def _expect(self, client_id: str) -> asyncio.Future:
        """Register before sending, so a fast reply can never arrive unexpected."""
        future = asyncio.get_running_loop().create_future()
        self.pending[client_id] = future
        return future

    async def _wait(self, client_id: str, future: asyncio.Future):
        try:
            return await asyncio.wait_for(future, REPLY_TIMEOUT_S)
        except TimeoutError:
            self.stats.timeouts += 1
            return ("timeout", None)
        finally:
            self.pending.pop(client_id, None)

    async def _chat(self, ws) -> None:
        # Spread the first messages out, as people read the topic first.
        await asyncio.sleep(random.uniform(2, self.gaps[1]))
        while not self.round_ended.is_set() and self.budget > 0:
            client_id = uuid.uuid4().hex
            text = random.choice(FLAGGED if random.random() < self.flagged else CLEAN)
            started = time.perf_counter()
            future = self._expect(client_id)
            await ws.send(
                json.dumps({"type": "send_message", "client_id": client_id, "text": text})
            )
            kind, payload = await self._wait(client_id, future)
            elapsed = time.perf_counter() - started
            if kind == "posted":
                self.stats.posted_s.append(elapsed)
            elif kind == "card":
                self.stats.card_s.append(elapsed)
                await self._answer(ws, client_id, payload)
            elif kind == "ended":
                return
            await asyncio.sleep(random.uniform(*self.gaps))

    async def _answer(self, ws, client_id: str, card: dict) -> None:
        await asyncio.sleep(random.uniform(2, 6))  # Reading the card.
        if self.round_ended.is_set():
            return  # The card closed with the round.
        choices = ["send_as_is", "revise", "dont_send"]
        if card.get("suggestion"):
            choices.append("accept_suggestion")
        if self.as_is is not None and random.random() < self.as_is:
            action = "send_as_is"
        else:
            action = random.choice(choices)
        self.stats.decisions[action] += 1
        frame = {"type": "card_decision", "action": action}
        if action == "revise":
            frame["text"] = random.choice(CLEAN)
        started = time.perf_counter()
        future = self._expect(client_id) if action != "dont_send" else None
        await ws.send(json.dumps(frame))
        if future is not None:
            kind, _ = await self._wait(client_id, future)
            if kind == "posted":
                self.stats.after_card_s.append(time.perf_counter() - started)


def summary(label: str, values: list[float]) -> str:
    if not values:
        return f"  {label:<34} -"
    values = sorted(values)
    p95 = values[min(len(values) - 1, round(0.95 * (len(values) - 1)))]
    return (
        f"  {label:<34} n={len(values):<4} median {statistics.median(values):5.2f}s   "
        f"p95 {p95:5.2f}s   slowest {values[-1]:5.2f}s"
    )


def report(stats: Stats, bots: list[Bot]) -> list[tuple[str, ...]]:
    """What participants waited for; returns the rooms where someone missed a message."""
    print("\nWhat participants waited for")
    print(summary("send -> own message on screen", stats.posted_s))
    print(summary("send -> card", stats.card_s))
    print(summary("card answered -> message on screen", stats.after_card_s))
    sent = len(stats.posted_s) + len(stats.card_s)
    print(f"\n  messages sent {sent}, cards {len(stats.card_s)}, decisions {dict(stats.decisions)}")
    print(f"  no answer within {REPLY_TIMEOUT_S}s: {stats.timeouts}")
    print(f"  sockets that failed: {stats.dropped_sockets}")
    print(f"  errors from the server: {dict(stats.errors) or 'none'}")
    # Everyone in a room must have seen the same messages.
    by_room: dict[tuple[str, ...], list[Bot]] = {}
    for bot in bots:
        by_room.setdefault(bot.members, []).append(bot)
    mismatched = [m for m, group in by_room.items() if len({frozenset(b.seen) for b in group}) > 1]
    print(f"  rooms where someone missed a message: {len(mismatched)} of {len(by_room)}")
    return mismatched


async def join_existing(args: argparse.Namespace) -> int:
    """Fill a session somebody else opened; they start and end the round from the console."""
    base = args.url.rstrip("/")
    code = args.join.upper()
    stats = Stats()
    async with httpx.AsyncClient(base_url=base, timeout=30) as http:
        info = await http.get(f"/api/join/{code}")
        if info.status_code != 200:
            print(f"No session with code {code}.")
            return 1
        if info.json()["phase"] != "lobby":
            print(f"Session {code} has already started; bots can only join in the lobby.")
            return 1
        joined = await asyncio.gather(
            *(http.post(f"/api/join/{code}", json={"consent": True}) for _ in range(args.people))
        )
        tokens = [r.raise_for_status().json()["token"] for r in joined]

    gaps = (args.min_gap, args.max_gap)
    bots = [Bot(base, t, stats, gaps, args.flagged, args.as_is) for t in tokens]
    readies = [asyncio.Event() for _ in bots]
    tasks = [asyncio.create_task(b.run(r)) for b, r in zip(bots, readies, strict=True)]
    await asyncio.gather(*(r.wait() for r in readies))
    print(f"{args.people} bots are in session {code}. Start the round from the console.")

    await asyncio.wait(
        [asyncio.create_task(b.round_started.wait()) for b in bots],
        timeout=args.wait * 60,
        return_when=asyncio.FIRST_COMPLETED,
    )
    if not any(b.round_started.is_set() for b in bots):
        print(f"The round did not start within {args.wait} minutes; leaving.")
        for task in tasks:
            task.cancel()
        return 1
    print("The round has started; the bots are chatting. Waiting for it to end.")
    await asyncio.wait(tasks)

    mismatched = report(stats, bots)
    ok = not (stats.timeouts or stats.dropped_sockets or mismatched)
    print("\nOK" if ok else "\nPROBLEMS: see above")
    return 0 if ok else 1


async def main(args: argparse.Namespace) -> int:
    if args.join:
        return await join_existing(args)
    token = os.environ.get("LOADTEST_STAFF_TOKEN") or getpass.getpass("Staff token: ")
    base = args.url.rstrip("/")
    staff = {"Authorization": f"Bearer {token}"}
    stats = Stats()

    async with httpx.AsyncClient(base_url=base, timeout=30) as http:
        config = (await http.get("/api/staff/config", headers=staff)).raise_for_status().json()
        topics = (await http.get("/api/staff/topics", headers=staff)).raise_for_status().json()
        if not topics:
            print("The topic library is empty: add a topic in the console first.")
            return 1
        session = (await http.post("/api/staff/sessions", headers=staff)).raise_for_status()
        session = session.json()
        print(f"Session {session['join_code']} ({session['id']}), topic: {topics[0]['title']}")
        print(f"Server: {json.dumps(config)[:300]}")

        joined = await asyncio.gather(
            *(
                http.post(f"/api/join/{session['join_code']}", json={"consent": True})
                for _ in range(args.people)
            )
        )
        tokens = [r.raise_for_status().json()["token"] for r in joined]

        gaps = (args.min_gap, args.max_gap)
        bots = [Bot(base, t, stats, gaps, args.flagged, args.as_is) for t in tokens]
        readies = [asyncio.Event() for _ in bots]
        tasks = [asyncio.create_task(b.run(r)) for b, r in zip(bots, readies, strict=True)]
        await asyncio.gather(*(r.wait() for r in readies))
        print(f"{args.people} joined and connected. Starting a {args.minutes}-minute round.")

        start = {
            "topic_id": topics[0]["id"],
            "round_seconds": round(args.minutes * 60),
            "messages_per_person": args.messages,
        }
        started = await http.post(
            f"/api/staff/sessions/{session['id']}/start", json=start, headers=staff
        )
        if started.status_code != 200:
            print(f"Start refused: {started.status_code} {started.text}")
            return 1
        rooms = started.json()["rooms"]
        print("Rooms: " + ", ".join(f"{r['label']} ({r['arm']}, {r['size']})" for r in rooms))

        began = time.perf_counter()
        while time.perf_counter() - began < args.minutes * 60 + 5:
            if all(b.round_ended.is_set() for b in bots):
                break
            await asyncio.sleep(1)

        # Read the debug feed before ending, while the round's checks are all in it.
        detail = (
            (await http.get(f"/api/staff/sessions/{session['id']}", headers=staff))
            .raise_for_status()
            .json()
        )
        await http.post(f"/api/staff/sessions/{session['id']}/end", headers=staff)
        await asyncio.wait(tasks, timeout=15)

    mismatched = report(stats, bots)

    checks = detail.get("debug_checks")
    if checks:
        outcomes = Counter(c["outcome"] for c in checks)
        reasons = Counter(c["fail_reason"] for c in checks if c["fail_reason"])
        latencies = [c["latency_ms"] / 1000 for c in checks if not c["fail_reason"]]
        print("\nWhat the model did (debug feed)")
        print(f"  outcomes {dict(outcomes)}")
        print(f"  failed open {sum(reasons.values())}: {dict(reasons) or 'none'}")
        print(summary("model check", latencies))
    else:
        print("\n(DEBUG_CONSOLE is off: no model figures. Failed-open counts are in the log.)")

    ok = not (stats.timeouts or stats.dropped_sockets or mismatched)
    print("\nOK" if ok else "\nPROBLEMS: see above")
    return 0 if ok else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--people", type=int, default=30)
    parser.add_argument("--minutes", type=float, default=4)
    parser.add_argument("--messages", type=int, default=8, help="Budget per person")
    parser.add_argument("--min-gap", type=float, default=15, help="Seconds between messages")
    parser.add_argument("--max-gap", type=float, default=45)
    parser.add_argument("--join", help="Join this existing session code instead of creating one")
    parser.add_argument(
        "--wait", type=float, default=30, help="With --join: minutes to wait for the start"
    )
    parser.add_argument(
        "--flagged", type=float, default=FLAGGED_SHARE, help="Share of messages meant to flag"
    )
    parser.add_argument(
        "--as-is", type=float, default=None, help="Chance a card is answered with send as is"
    )
    sys.exit(asyncio.run(main(parser.parse_args())))
