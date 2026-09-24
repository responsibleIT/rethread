"""Assigned, never chosen, never linked to a person, gone when the session ends.

Names are single, gentle, non-predator animals. Animals whose names double as insults in
English (donkey, cow, pig, sloth, goat, sheep, chicken) are left out on purpose: in a tool
about remarks aimed at the person, "@Donkey" should not read as one.
"""

import random

ANIMALS = [
    "Alpaca",
    "Antelope",
    "Beaver",
    "Budgie",
    "Butterfly",
    "Canary",
    "Capybara",
    "Chinchilla",
    "Deer",
    "Dormouse",
    "Dove",
    "Dugong",
    "Elephant",
    "Fawn",
    "Finch",
    "Gazelle",
    "Giraffe",
    "Hamster",
    "Hare",
    "Kangaroo",
    "Koala",
    "Lamb",
    "Llama",
    "Manatee",
    "Marmot",
    "Okapi",
    "Panda",
    "Parakeet",
    "Pika",
    "Pony",
    "Quokka",
    "Rabbit",
    "Reindeer",
    "Squirrel",
    "Tapir",
    "Tortoise",
    "Wallaby",
    "Wombat",
    "Yak",
    "Zebra",
]


def assign_pseudonym(taken: set[str], rng: random.Random | None = None) -> str:
    rng = rng or random.SystemRandom()
    free = [name for name in ANIMALS if name not in taken]
    if free:
        return rng.choice(free)
    # More people than animals: number them, still a single animal name.
    n = 2
    while True:
        for name in ANIMALS:
            if f"{name} {n}" not in taken:
                return f"{name} {n}"
        n += 1
