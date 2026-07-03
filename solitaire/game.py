from __future__ import annotations

import time
from dataclasses import dataclass
from enum import Enum
from typing import Any

from .card import Card
from .constants import (
    BASE_MOVE_SCORE,
    FLIP_SCORE,
    FOUNDATION_COUNT,
    FOUNDATION_SCORE,
    TABLEAU_COUNT,
    UNDO_PENALTY,
    WASTE_TO_TABLEAU_SCORE,
)
from .deck import Deck
from .pile import Pile, PileKind


class MoveResult(str, Enum):
    OK = "ok"
    ILLEGAL = "illegal"
    EMPTY_STOCK = "empty_stock"
    RECYCLED = "recycled"
    WON = "won"


@dataclass(slots=True)
class MoveRecord:
    snapshot: dict[str, Any]
    description: str


@dataclass(frozen=True, slots=True)
class MoveHint:
    source: tuple[PileKind, int]
    card_index: int
    destination: tuple[PileKind, int]
    label: str


class SolitaireGame:
    def __init__(self, seed: int | None = None, auto_reset: bool = True) -> None:
        self.seed = seed
        self.stock = Pile(PileKind.STOCK, 0)
        self.waste = Pile(PileKind.WASTE, 0)
        self.foundations = [Pile(PileKind.FOUNDATION, i) for i in range(FOUNDATION_COUNT)]
        self.tableau = [Pile(PileKind.TABLEAU, i) for i in range(TABLEAU_COUNT)]
        self.score = 0
        self.moves = 0
        self.started_at = time.monotonic()
        self.paused_duration = 0.0
        self.pause_started: float | None = None
        self.undo_stack: list[MoveRecord] = []
        if auto_reset:
            self.reset(seed)

    def reset(self, seed: int | None = None) -> None:
        self.seed = seed
        deck = Deck.standard(seed)
        self.stock.cards.clear()
        self.waste.cards.clear()
        for pile in [*self.foundations, *self.tableau]:
            pile.cards.clear()

        for column in range(TABLEAU_COUNT):
            for row in range(column + 1):
                card = deck.draw()
                card.face_up = row == column
                self.tableau[column].push(card)

        self.stock.cards = deck.cards
        self.score = 0
        self.moves = 0
        self.started_at = time.monotonic()
        self.paused_duration = 0.0
        self.pause_started = None
        self.undo_stack.clear()

    def restart(self) -> None:
        self.reset(self.seed)

    def elapsed_seconds(self) -> int:
        paused = self.paused_duration
        if self.pause_started is not None:
            paused += time.monotonic() - self.pause_started
        return max(0, int(time.monotonic() - self.started_at - paused))

    def set_paused(self, paused: bool) -> None:
        if paused and self.pause_started is None:
            self.pause_started = time.monotonic()
        elif not paused and self.pause_started is not None:
            self.paused_duration += time.monotonic() - self.pause_started
            self.pause_started = None

    def snapshot(self) -> dict[str, Any]:
        return {
            "stock": [card.clone() for card in self.stock.cards],
            "waste": [card.clone() for card in self.waste.cards],
            "foundations": [[card.clone() for card in pile.cards] for pile in self.foundations],
            "tableau": [[card.clone() for card in pile.cards] for pile in self.tableau],
            "score": self.score,
            "moves": self.moves,
            "started_at": self.started_at,
            "paused_duration": self.paused_duration,
            "pause_started": self.pause_started,
        }

    def restore(self, snapshot: dict[str, Any]) -> None:
        self.stock.cards = snapshot["stock"]
        self.waste.cards = snapshot["waste"]
        for pile, cards in zip(self.foundations, snapshot["foundations"]):
            pile.cards = cards
        for pile, cards in zip(self.tableau, snapshot["tableau"]):
            pile.cards = cards
        self.score = snapshot["score"]
        self.moves = snapshot["moves"]
        self.started_at = snapshot["started_at"]
        self.paused_duration = snapshot["paused_duration"]
        self.pause_started = snapshot["pause_started"]

    def undo(self) -> bool:
        if not self.undo_stack:
            return False
        record = self.undo_stack.pop()
        self.restore(record.snapshot)
        self.score = max(0, self.score + UNDO_PENALTY)
        return True

    def draw_stock(self, count: int = 1) -> MoveResult:
        if self.stock.is_empty():
            if self.waste.is_empty():
                return MoveResult.EMPTY_STOCK
            self._record("recycle waste")
            self.recycle_waste()
            self.moves += 1
            return MoveResult.RECYCLED
        self._record("draw stock")
        for _ in range(min(count, len(self.stock.cards))):
            card = self.stock.pop()
            card.face_up = True
            self.waste.push(card)
        self.moves += 1
        return MoveResult.OK

    def recycle_waste(self) -> None:
        if self.waste.is_empty():
            return
        recycled = list(reversed(self.waste.cards))
        for card in recycled:
            card.face_up = False
        self.stock.cards = recycled
        self.waste.cards.clear()

    def can_move_to_foundation(self, card: Card, foundation: Pile) -> bool:
        if not card.face_up:
            return False
        top = foundation.top()
        if top is None:
            return card.rank == 1
        return card.suit == top.suit and card.rank == top.rank + 1

    def can_move_to_tableau(self, cards: list[Card], tableau: Pile) -> bool:
        if not cards or not self.is_valid_sequence(cards):
            return False
        first = cards[0]
        top = tableau.top()
        if top is None:
            return first.rank == 13
        return top.face_up and first.color != top.color and first.rank == top.rank - 1

    def is_valid_sequence(self, cards: list[Card]) -> bool:
        if any(not card.face_up for card in cards):
            return False
        for upper, lower in zip(cards, cards[1:]):
            if upper.color == lower.color or upper.rank != lower.rank + 1:
                return False
        return True

    def can_pick_up(self, pile: Pile, card_index: int) -> bool:
        if card_index < 0 or card_index >= len(pile.cards):
            return False
        if pile.kind in {PileKind.STOCK, PileKind.FOUNDATION, PileKind.WASTE}:
            return card_index == len(pile.cards) - 1 and pile.cards[card_index].face_up
        return self.is_valid_sequence(pile.cards[card_index:])

    def move_cards(self, source: Pile, card_index: int, dest: Pile) -> MoveResult:
        if source is dest or not self.can_pick_up(source, card_index):
            return MoveResult.ILLEGAL
        moving = source.cards[card_index:]
        if dest.kind == PileKind.FOUNDATION:
            if len(moving) != 1 or not self.can_move_to_foundation(moving[0], dest):
                return MoveResult.ILLEGAL
        elif dest.kind == PileKind.TABLEAU:
            if not self.can_move_to_tableau(moving, dest):
                return MoveResult.ILLEGAL
        else:
            return MoveResult.ILLEGAL

        self._record(f"move {moving[0].label}")
        source.remove_from(card_index)
        dest.extend(moving)
        self._after_successful_move(source, dest)
        return MoveResult.WON if self.is_won() else MoveResult.OK

    def auto_move_to_foundation(self, source: Pile) -> MoveResult:
        if source.is_empty():
            return MoveResult.ILLEGAL
        card_index = len(source.cards) - 1
        for foundation in self.foundations:
            if self.can_move_to_foundation(source.cards[card_index], foundation):
                return self.move_cards(source, card_index, foundation)
        return MoveResult.ILLEGAL

    def find_hint(self) -> MoveHint | None:
        for source in [self.waste, *self.tableau]:
            if source.is_empty():
                continue
            for card_index in self._pickable_indices(source):
                moving = source.cards[card_index:]
                for dest in self.foundations:
                    if len(moving) == 1 and self.can_move_to_foundation(moving[0], dest):
                        return MoveHint((source.kind, source.index), card_index, (dest.kind, dest.index), "Move to foundation")
                for dest in self.tableau:
                    if dest is not source and self.can_move_to_tableau(moving, dest):
                        return MoveHint((source.kind, source.index), card_index, (dest.kind, dest.index), "Move to tableau")
        if not self.stock.is_empty():
            return MoveHint((PileKind.STOCK, 0), len(self.stock.cards) - 1, (PileKind.WASTE, 0), "Draw from stock")
        if not self.waste.is_empty():
            return MoveHint((PileKind.WASTE, 0), len(self.waste.cards) - 1, (PileKind.STOCK, 0), "Recycle waste")
        return None

    def auto_complete_step(self) -> bool:
        if any(any(not card.face_up for card in pile.cards) for pile in self.tableau):
            return False
        if self.stock.cards or self.waste.cards:
            return False
        candidates = sorted(
            [pile for pile in self.tableau if not pile.is_empty()],
            key=lambda pile: pile.top().rank if pile.top() else 99,
        )
        for source in candidates:
            if self.auto_move_to_foundation(source) != MoveResult.ILLEGAL:
                return True
        return False

    def is_won(self) -> bool:
        return sum(len(pile.cards) for pile in self.foundations) == 52

    def pile_from_key(self, key: tuple[PileKind, int]) -> Pile:
        kind, index = key
        if kind == PileKind.STOCK:
            return self.stock
        if kind == PileKind.WASTE:
            return self.waste
        if kind == PileKind.FOUNDATION:
            return self.foundations[index]
        if kind == PileKind.TABLEAU:
            return self.tableau[index]
        raise ValueError(f"Unknown pile kind: {kind}")

    def _record(self, description: str) -> None:
        self.undo_stack.append(MoveRecord(self.snapshot(), description))

    def _after_successful_move(self, source: Pile, dest: Pile) -> None:
        self.moves += 1
        if dest.kind == PileKind.FOUNDATION:
            self.score += FOUNDATION_SCORE
        elif source.kind == PileKind.WASTE and dest.kind == PileKind.TABLEAU:
            self.score += WASTE_TO_TABLEAU_SCORE
        else:
            self.score += BASE_MOVE_SCORE

        # Klondike flips the newly exposed tableau card immediately after a move.
        if source.kind == PileKind.TABLEAU and source.cards and not source.top().face_up:
            source.top().face_up = True
            self.score += FLIP_SCORE

    def _pickable_indices(self, pile: Pile) -> list[int]:
        return [index for index in range(len(pile.cards)) if self.can_pick_up(pile, index)]
