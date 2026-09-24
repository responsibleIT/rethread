import random
from collections import Counter

import pytest

from app.domain.allocation import MIN_ROOM_SIZE, deal, max_pairs, propose_pairs
from app.domain.models import Condition


@pytest.mark.parametrize(("headcount", "pairs"), [(4, 1), (10, 1), (16, 2), (30, 3), (34, 3)])
def test_propose_pairs_aims_at_rooms_of_five(headcount, pairs):
    assert propose_pairs(headcount) == pairs


def test_deal_balances_rooms_and_conditions():
    seats = deal([str(i) for i in range(30)], pairs=3, rng=random.Random(1))
    sizes = Counter((s.pair, s.condition) for s in seats)
    assert len(sizes) == 6
    assert set(sizes.values()) == {5}
    assert Counter(s.condition for s in seats) == {
        Condition.MODERATED: 15,
        Condition.UNMODERATED: 15,
    }


@pytest.mark.parametrize("headcount", range(4, 41))
def test_no_room_is_ever_smaller_than_two(headcount):
    for pairs in range(1, max_pairs(headcount) + 1):
        seats = deal([str(i) for i in range(headcount)], pairs, rng=random.Random(headcount))
        sizes = Counter((s.pair, s.condition) for s in seats)
        assert len(sizes) == 2 * pairs
        assert min(sizes.values()) >= MIN_ROOM_SIZE


def test_max_pairs():
    assert [max_pairs(n) for n in (3, 4, 7, 8, 30)] == [0, 1, 1, 2, 7]
