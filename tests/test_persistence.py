from __future__ import annotations

from solitaire.game import MoveResult, SolitaireGame
from solitaire.persistence import load_game, save_game


def test_save_and_load_preserves_game_state_and_undo(tmp_path, monkeypatch) -> None:
    save_path = tmp_path / "savegame.json"
    monkeypatch.setattr("solitaire.persistence.SAVE_PATH", save_path)

    game = SolitaireGame(seed=42)
    game.draw_stock(3)
    before_stock = [card.id for card in game.stock.cards]
    before_waste = [card.id for card in game.waste.cards]
    save_game(game)

    loaded = load_game()
    assert loaded is not None
    assert [card.id for card in loaded.stock.cards] == before_stock
    assert [card.id for card in loaded.waste.cards] == before_waste
    assert len(loaded.undo_stack) == 1
    assert loaded.undo()
    assert len(loaded.waste.cards) == 0
    assert len(loaded.stock.cards) == 24


def test_loaded_game_can_continue_drawing_after_recycle(tmp_path, monkeypatch) -> None:
    save_path = tmp_path / "savegame.json"
    monkeypatch.setattr("solitaire.persistence.SAVE_PATH", save_path)

    game = SolitaireGame(seed=8)
    while game.stock.cards:
        game.draw_stock()
    assert game.draw_stock() == MoveResult.RECYCLED
    save_game(game)

    loaded = load_game()
    assert loaded is not None
    assert all(not card.face_up for card in loaded.stock.cards)
    assert loaded.draw_stock() == MoveResult.OK
    assert len(loaded.waste.cards) == 1
