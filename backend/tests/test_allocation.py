import random
from collections import Counter

import pytest

from app.domain.allocation import (
    MAX_ROOM_SIZE,
    MIN_ROOM_SIZE,
    deal,
    max_rooms,
    min_rooms,
    propose_rooms,
)


@pytest.mark.parametrize(
    ("headcount", "rooms"),
    [(2, 1), (4, 1), (5, 1), (6, 2), (7, 2), (8, 2), (10, 2), (11, 3), (30, 6), (31, 7)],
)
def test_propose_the_fewest_rooms_of_at_most_five(headcount, rooms):
    assert propose_rooms(headcount) == rooms


def test_room_count_limits():
    assert [min_rooms(n) for n in (2, 5, 6, 10, 11)] == [1, 1, 2, 2, 3]
    assert [max_rooms(n) for n in (1, 2, 3, 4, 5, 30)] == [0, 1, 1, 2, 2, 15]


@pytest.mark.parametrize("headcount", range(2, 41))
def test_every_allowed_split_keeps_rooms_between_two_and_five(headcount):
    for rooms in range(min_rooms(headcount), max_rooms(headcount) + 1):
        seats = deal([str(i) for i in range(headcount)], rooms, rng=random.Random(headcount))
        sizes = Counter(s.room for s in seats)
        assert len(sizes) == rooms
        assert min(sizes.values()) >= MIN_ROOM_SIZE and max(sizes.values()) <= MAX_ROOM_SIZE
        assert max(sizes.values()) - min(sizes.values()) <= 1
