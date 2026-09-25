import random
from collections import Counter

import pytest

from app.domain.allocation import MIN_ROOM_SIZE, deal, max_rooms, propose_rooms


@pytest.mark.parametrize(("headcount", "rooms"), [(2, 1), (4, 1), (7, 1), (8, 2), (10, 2), (30, 6)])
def test_propose_rooms_aims_at_rooms_of_five(headcount, rooms):
    assert propose_rooms(headcount) == rooms


def test_max_rooms():
    assert [max_rooms(n) for n in (1, 2, 3, 4, 5, 30)] == [0, 1, 1, 2, 2, 15]


@pytest.mark.parametrize("headcount", range(2, 41))
def test_rooms_are_even_and_never_smaller_than_two(headcount):
    for rooms in range(1, max_rooms(headcount) + 1):
        seats = deal([str(i) for i in range(headcount)], rooms, rng=random.Random(headcount))
        sizes = Counter(s.room for s in seats)
        assert len(sizes) == rooms
        assert min(sizes.values()) >= MIN_ROOM_SIZE
        assert max(sizes.values()) - min(sizes.values()) <= 1
