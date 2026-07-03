from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .card import Card


class PileKind(str, Enum):
    STOCK = "stock"
    WASTE = "waste"
    FOUNDATION = "foundation"
    TABLEAU = "tableau"


@dataclass(slots=True)
class Pile:
    kind: PileKind
    index: int
    cards: list[Card] = field(default_factory=list)

    def top(self) -> Card | None:
        return self.cards[-1] if self.cards else None

    def push(self, card: Card) -> None:
        self.cards.append(card)

    def extend(self, cards: list[Card]) -> None:
        self.cards.extend(cards)

    def pop(self) -> Card:
        return self.cards.pop()

    def remove_from(self, card_index: int) -> list[Card]:
        moving = self.cards[card_index:]
        del self.cards[card_index:]
        return moving

    def is_empty(self) -> bool:
        return not self.cards
