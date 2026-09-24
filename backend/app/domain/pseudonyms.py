"""Assigned, never chosen, never linked to a person, gone when the session ends."""

import random

_ADJECTIVES = [
    "Amber",
    "Brisk",
    "Cobalt",
    "Dusky",
    "Ember",
    "Fern",
    "Gentle",
    "Hazel",
    "Indigo",
    "Jade",
    "Keen",
    "Lunar",
    "Misty",
    "Nimble",
    "Olive",
    "Plum",
    "Quiet",
    "Russet",
    "Silver",
    "Teal",
    "Umber",
    "Velvet",
    "Willow",
    "Zesty",
]
_NOUNS = [
    "Heron",
    "Otter",
    "Falcon",
    "Badger",
    "Lynx",
    "Marten",
    "Wren",
    "Stoat",
    "Finch",
    "Hare",
    "Newt",
    "Plover",
    "Raven",
    "Seal",
    "Tern",
    "Vole",
    "Egret",
    "Ibis",
]


def assign_pseudonym(taken: set[str], rng: random.Random | None = None) -> str:
    rng = rng or random.SystemRandom()
    for _ in range(200):
        name = f"{rng.choice(_ADJECTIVES)} {rng.choice(_NOUNS)}"
        if name not in taken:
            return name
    # Space exhausted: fall back to a numbered name.
    n = len(taken) + 1
    while f"Guest {n}" in taken:
        n += 1
    return f"Guest {n}"
