from app.domain.pseudonyms import ANIMALS, assign_pseudonym


def test_names_are_single_and_unique():
    assert len(set(ANIMALS)) == len(ANIMALS)
    assert all(" " not in name for name in ANIMALS)


def test_every_participant_gets_a_distinct_name_even_past_the_list():
    taken: set[str] = set()
    for _ in range(len(ANIMALS) + 10):
        taken.add(assign_pseudonym(taken))
    assert len(taken) == len(ANIMALS) + 10
