from __future__ import annotations

from collections import Counter

from solitaire.card import Card
from solitaire.game import MoveResult, SolitaireGame
from solitaire.pile import PileKind


def card_ids(game: SolitaireGame) -> list[str]:
    return [
        card.id
        for pile in [game.stock, game.waste, *game.foundations, *game.tableau]
        for card in pile.cards
    ]


def test_initial_deal_has_correct_shape_and_one_face_up_per_column() -> None:
    game = SolitaireGame(seed=7)
    assert [len(p.cards) for p in game.tableau] == [1, 2, 3, 4, 5, 6, 7]
    assert len(game.stock.cards) == 24
    assert len(game.waste.cards) == 0
    assert sum(len(p.cards) for p in game.foundations) == 0
    for pile in game.tableau:
        assert pile.cards[-1].face_up
        assert all(not card.face_up for card in pile.cards[:-1])


def test_tableau_rule_requires_descending_alternating_sequence() -> None:
    game = SolitaireGame(seed=1)
    dest = game.tableau[0]
    dest.cards = [Card("spades", 9, True)]
    assert game.can_move_to_tableau([Card("hearts", 8, True)], dest)
    assert not game.can_move_to_tableau([Card("clubs", 8, True)], dest)
    assert not game.can_move_to_tableau([Card("hearts", 9, True)], dest)


def test_foundation_rule_requires_ace_then_same_suit_ascending() -> None:
    game = SolitaireGame(seed=1)
    foundation = game.foundations[0]
    assert game.can_move_to_foundation(Card("hearts", 1, True), foundation)
    assert not game.can_move_to_foundation(Card("hearts", 2, True), foundation)
    foundation.cards = [Card("hearts", 1, True)]
    assert game.can_move_to_foundation(Card("hearts", 2, True), foundation)
    assert not game.can_move_to_foundation(Card("diamonds", 2, True), foundation)


def test_move_sequence_and_flip_exposed_tableau_card() -> None:
    game = SolitaireGame(seed=1)
    source = game.tableau[0]
    dest = game.tableau[1]
    source.cards = [Card("clubs", 10, False), Card("hearts", 9, True), Card("clubs", 8, True)]
    dest.cards = [Card("spades", 10, True)]
    result = game.move_cards(source, 1, dest)
    assert result == MoveResult.OK
    assert [card.rank for card in dest.cards] == [10, 9, 8]
    assert source.cards[0].face_up


def test_illegal_move_does_not_change_state() -> None:
    game = SolitaireGame(seed=1)
    source = game.tableau[0]
    dest = game.tableau[1]
    source.cards = [Card("hearts", 9, True)]
    dest.cards = [Card("diamonds", 10, True)]
    before = game.snapshot()
    assert game.move_cards(source, 0, dest) == MoveResult.ILLEGAL
    assert [card.id for card in game.tableau[0].cards] == [card.id for card in before["tableau"][0]]
    assert [card.id for card in game.tableau[1].cards] == [card.id for card in before["tableau"][1]]


def test_empty_stock_recycles_waste_in_klondike_order() -> None:
    game = SolitaireGame(seed=1)
    original_order = [card.id for card in game.stock.cards]
    while game.stock.cards:
        assert game.draw_stock() == MoveResult.OK
    assert [card.id for card in game.waste.cards] == list(reversed(original_order))
    assert game.draw_stock() == MoveResult.RECYCLED
    assert [card.id for card in game.stock.cards] == original_order
    assert len(game.waste.cards) == 0
    assert all(not card.face_up for card in game.stock.cards)
    assert game.draw_stock() == MoveResult.OK
    assert game.waste.cards[-1].id == original_order[-1]
    assert Counter(card_ids(game)).most_common(1)[0][1] == 1
    assert len(card_ids(game)) == 52


def test_undo_restores_previous_state() -> None:
    game = SolitaireGame(seed=1)
    before = game.snapshot()
    assert game.draw_stock() == MoveResult.OK
    assert game.undo()
    assert [card.id for card in game.stock.cards] == [card.id for card in before["stock"]]
    assert len(game.waste.cards) == 0


def test_undo_restores_recycled_stock() -> None:
    game = SolitaireGame(seed=1)
    while game.stock.cards:
        game.draw_stock()
    before = game.snapshot()
    assert game.draw_stock() == MoveResult.RECYCLED
    assert game.undo()
    assert len(game.stock.cards) == 0
    assert [card.id for card in game.waste.cards] == [card.id for card in before["waste"]]
    assert all(card.face_up for card in game.waste.cards)


def test_stock_can_recycle_twenty_complete_cycles_without_card_loss() -> None:
    game = SolitaireGame(seed=1)
    all_ids = sorted(card_ids(game))

    for _ in range(20):
        drawn_this_cycle: list[str] = []
        while game.stock.cards:
            assert game.draw_stock() == MoveResult.OK
            drawn_this_cycle.append(game.waste.cards[-1].id)
        assert len(drawn_this_cycle) == 24
        assert game.draw_stock() == MoveResult.RECYCLED
        assert len(game.stock.cards) == 24
        assert len(game.waste.cards) == 0
        assert all(not card.face_up for card in game.stock.cards)
        assert sorted(card_ids(game)) == all_ids
        assert Counter(card_ids(game)).most_common(1)[0][1] == 1

    assert game.draw_stock() == MoveResult.OK
    assert len(game.stock.cards) == 23
    assert len(game.waste.cards) == 1
    assert sorted(card_ids(game)) == all_ids


def test_draw_three_mode_draws_up_to_three_cards() -> None:
    game = SolitaireGame(seed=1)
    assert game.draw_stock(3) == MoveResult.OK
    assert len(game.waste.cards) == 3
    assert len(game.stock.cards) == 21
    while len(game.stock.cards) > 2:
        game.draw_stock(3)
    assert len(game.stock.cards) == 0
    assert len(game.waste.cards) == 24


def test_win_detection() -> None:
    game = SolitaireGame(seed=1)
    game.stock.cards.clear()
    game.waste.cards.clear()
    for pile in game.tableau:
        pile.cards.clear()
    for index, pile in enumerate(game.foundations):
        suit = ("clubs", "diamonds", "hearts", "spades")[index]
        pile.cards = [Card(suit, rank, True) for rank in range(1, 14)]
    assert game.is_won()


def test_new_games_with_different_seeds_generate_different_stock() -> None:
    first = SolitaireGame(seed=10)
    second = SolitaireGame(seed=11)
    assert [card.id for card in first.stock.cards] != [card.id for card in second.stock.cards]


def test_pile_lookup() -> None:
    game = SolitaireGame(seed=3)
    assert game.pile_from_key((PileKind.TABLEAU, 4)) is game.tableau[4]
