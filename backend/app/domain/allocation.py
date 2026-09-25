"""Dealing participants into rooms (OVERVIEW section 3, Starting).

The facilitator chooses how many rooms and which arm each one gets. People are shuffled and
dealt round-robin, so rooms differ in size by at most one and join order decides nothing.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass

MAX_ROOM_SIZE = 5  # Rooms hold at most five people when the round starts.
MIN_ROOM_SIZE = 2  # A room of one is not a discussion.
MIN_HEADCOUNT = MIN_ROOM_SIZE


def max_rooms(headcount: int) -> int:
    """The most rooms that keep every room at MIN_ROOM_SIZE or more. Zero if too few people."""
    return headcount // MIN_ROOM_SIZE


def min_rooms(headcount: int) -> int:
    """The fewest rooms that keep every room at MAX_ROOM_SIZE or fewer."""
    return max(1, -(-headcount // MAX_ROOM_SIZE))


def propose_rooms(headcount: int) -> int:
    """The fewest rooms of at most five: eight people make two rooms of four."""
    return min(min_rooms(headcount), max(1, max_rooms(headcount)))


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
