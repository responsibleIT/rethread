"""The room's temperature, for the big screen: a playful gauge, not a measurement. It is
shown as weather: calm, windy, rain, storm.

Heat comes from messages that went out while the tool still flagged them (sent as is, or
posted with the card suppressed). Every event fades with a half-life, so a session that
calmed down cools again, and clean messages dilute it: a lively, mostly civil session stays
windy even with the odd flag. Calm means the session is quiet: few messages, and no heat left.

Heating is immediate; cooling is one step at a time, so a stormy session never drops
straight from storm to calm.

One gauge per room, divided by the room's headcount, shown by room label (never its arm).
In a room of two to five, a change right after a message can hint at who sent a flagged one
anyway; that was accepted for the workshop (2026-10-23). Only timestamps and weights are
kept, in memory, never text.
"""

import math
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

# Heat lingers longer than activity: after a row, the weather takes a while to clear.
HEAT_HALF_LIFE_S = 75.0
ACTIVITY_HALF_LIFE_S = 45.0
# Cooling goes down one level at most this often.
COOL_STEP_S = 20.0

# How much one flagged message sent anyway adds, by signal. Unsupported claims count, but
# less: asking for evidence is not the same as escalating.
WEIGHTS = {"person": 1.0, "argument": 1.0, "unsupported": 0.5}

# The session is quiet (calm) with fewer recent messages than this in all, or per person, and
# less heat than EMBERS left. At full pace (8 messages in 6 minutes) each person has about
# 1.4 recent messages.
QUIET_TOTAL = 3.0
QUIET_PER_PERSON = 0.5
EMBERS = 0.5
# Rain, then storm, needs all three: enough recent heat in all (so two cards do not bring a
# storm to a small room), per person, and as a share of the recent messages (so clean
# messages dilute it). About two flagged messages sent anyway within a minute bring rain,
# three or more in quick succession a storm.
RAIN_TOTAL, RAIN_PER_PERSON, RAIN_SHARE = 1.5, 0.15, 0.25
STORM_TOTAL, STORM_PER_PERSON, STORM_SHARE = 3.0, 0.4, 0.4


class Level(StrEnum):
    CALM = "calm"
    WINDY = "windy"
    RAIN = "rain"
    STORM = "storm"


_ORDER = list(Level)


def rougher(a: Level, b: Level) -> Level:
    return max(a, b, key=_ORDER.index)


@dataclass
class Thermometer:
    messages: list[datetime] = field(default_factory=list)
    flags: list[tuple[datetime, float]] = field(default_factory=list)
    shown: Level = Level.CALM
    shown_since: datetime | None = None

    def posted(self, at: datetime, flagged_signal: str | None = None) -> None:
        self.messages.append(at)
        if flagged_signal is not None:
            self.flags.append((at, WEIGHTS.get(flagged_signal, 1.0)))

    def read(self, at: datetime, headcount: int) -> Level:
        """The level to show: up at once, down one step per COOL_STEP_S."""
        target = self.level(at, headcount)
        if target == self.shown:
            return self.shown
        if _ORDER.index(target) < _ORDER.index(self.shown):
            if self.shown_since and (at - self.shown_since).total_seconds() < COOL_STEP_S:
                return self.shown
            target = _ORDER[_ORDER.index(self.shown) - 1]
        self.shown, self.shown_since = target, at
        return target

    def level(self, at: datetime, headcount: int) -> Level:
        """The level the numbers call for right now, without smoothing."""
        people = max(headcount, 1)
        recent = sum(_fade(t, at, ACTIVITY_HALF_LIFE_S) for t in self.messages)
        activity = recent / people
        heat = sum(w * _fade(t, at, HEAT_HALF_LIFE_S) for t, w in self.flags)
        share = heat / recent if recent else 0.0
        if heat >= STORM_TOTAL and heat / people >= STORM_PER_PERSON and share >= STORM_SHARE:
            return Level.STORM
        if heat >= RAIN_TOTAL and heat / people >= RAIN_PER_PERSON and share >= RAIN_SHARE:
            return Level.RAIN
        if heat < EMBERS and (recent < QUIET_TOTAL or activity < QUIET_PER_PERSON):
            return Level.CALM
        return Level.WINDY


def _fade(then: datetime, at: datetime, half_life: float) -> float:
    age = max(0.0, (at - then).total_seconds())
    return math.pow(0.5, age / half_life)
