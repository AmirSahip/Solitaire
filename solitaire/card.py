from __future__ import annotations

from dataclasses import dataclass

from .constants import RED_SUITS


RANK_LABELS: dict[int, str] = {
    1: "A",
    11: "J",
    12: "Q",
    13: "K",
}

SUIT_SYMBOLS: dict[str, str] = {
    "clubs": "\u2663",
    "diamonds": "\u2666",
    "hearts": "\u2665",
    "spades": "\u2660",
}


@dataclass(slots=True)
class Card:
    suit: str
    rank: int
    face_up: bool = False

    @property
    def color(self) -> str:
        return "red" if self.suit in RED_SUITS else "black"

    @property
    def rank_label(self) -> str:
        return RANK_LABELS.get(self.rank, str(self.rank))

    @property
    def suit_symbol(self) -> str:
        return SUIT_SYMBOLS[self.suit]

    @property
    def label(self) -> str:
        return f"{self.rank_label}{self.suit_symbol}"

    @property
    def id(self) -> str:
        return f"{self.suit}-{self.rank}"

    def clone(self) -> "Card":
        return Card(self.suit, self.rank, self.face_up)
