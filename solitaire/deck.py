from __future__ import annotations

import random
from dataclasses import dataclass

from .card import Card
from .constants import RANKS, SUITS


@dataclass(slots=True)
class Deck:
    cards: list[Card]

    @classmethod
    def standard(cls, seed: int | None = None) -> "Deck":
        cards = [Card(suit, rank) for suit in SUITS for rank in RANKS]
        rng = random.Random(seed)
        rng.shuffle(cards)
        return cls(cards)

    def draw(self) -> Card:
        if not self.cards:
            raise IndexError("Cannot draw from an empty deck.")
        return self.cards.pop()

    def __len__(self) -> int:
        return len(self.cards)
