"""Dealing participants into rooms (OVERVIEW section 3, Starting).

The facilitator chooses how many rooms and which arm each one gets. People are shuffled and
dealt round-robin, so rooms differ in size by at most one and join order decides nothing.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass

TARGET_ROOM_SIZE = 5
MIN_ROOM_SIZE = 2  # A room of one is not a discussion.
MIN_HEADCOUNT = MIN_ROOM_SIZE


def max_rooms(headcount: int) -> int:
    """The most rooms that keep every room at MIN_ROOM_SIZE or more. Zero if too few people."""
    return headcount // MIN_ROOM_SIZE


def propose_rooms(headcount: int) -> int:
    """Aim at rooms of five, within what the headcount allows."""
    return max(1, min(round(headcount / TARGET_ROOM_SIZE), max_rooms(headcount)))


@dataclass(frozen=True)
class Seat:
    participant_id: str
    room: int  # Index into the rooms, in the order the facilitator listed them.


def deal(
    participant_ids: Sequence[str], rooms: int, rng: random.Random | None = None
) -> list[Seat]:
    if rooms < 1:
        raise ValueError("rooms must be at least 1")
    order = list(participant_ids)
    (rng or random.SystemRandom()).shuffle(order)
    return [Seat(participant_id=pid, room=i % rooms) for i, pid in enumerate(order)]
