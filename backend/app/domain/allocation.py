"""Dealing participants into pairs of rooms (OVERVIEW §3, Starting)."""

import random
from collections.abc import Sequence
from dataclasses import dataclass

from app.domain.models import Condition

TARGET_ROOM_SIZE = 5
MIN_ROOM_SIZE = 2  # A room of one is not a discussion.
MIN_HEADCOUNT = 2 * MIN_ROOM_SIZE


def max_pairs(headcount: int) -> int:
    """The most pairs that keep every room at MIN_ROOM_SIZE or more. Zero if too few people."""
    return headcount // MIN_HEADCOUNT


def propose_pairs(headcount: int) -> int:
    """Aim at rooms of five: one pair per ten people, within what the headcount allows."""
    return max(1, min(round(headcount / (2 * TARGET_ROOM_SIZE)), max_pairs(headcount)))


@dataclass(frozen=True)
class Seat:
    participant_id: str
    pair: int
    condition: Condition


def deal(
    participant_ids: Sequence[str], pairs: int, rng: random.Random | None = None
) -> list[Seat]:
    """Shuffle, then deal alternately into the moderated and unmoderated room of each pair.

    Join order decides nothing: the shuffle means arriving together does not seat you together.
    """
    if pairs < 1:
        raise ValueError("pairs must be at least 1")
    order = list(participant_ids)
    (rng or random.SystemRandom()).shuffle(order)
    return [
        Seat(
            participant_id=pid,
            pair=(i // 2) % pairs,
            condition=Condition.MODERATED if i % 2 == 0 else Condition.UNMODERATED,
        )
        for i, pid in enumerate(order)
    ]
