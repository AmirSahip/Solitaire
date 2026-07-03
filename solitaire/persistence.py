from __future__ import annotations

import json
import logging
import time
from typing import Any

from .card import Card
from .constants import SAVE_PATH
from .game import MoveRecord, SolitaireGame


def card_to_data(card: Card) -> dict[str, Any]:
    return {"suit": card.suit, "rank": card.rank, "face_up": card.face_up}


def card_from_data(data: dict[str, Any]) -> Card:
    return Card(str(data["suit"]), int(data["rank"]), bool(data["face_up"]))


def snapshot_to_data(snapshot: dict[str, Any]) -> dict[str, Any]:
    return {
        "stock": [card_to_data(card) for card in snapshot["stock"]],
        "waste": [card_to_data(card) for card in snapshot["waste"]],
        "foundations": [[card_to_data(card) for card in pile] for pile in snapshot["foundations"]],
        "tableau": [[card_to_data(card) for card in pile] for pile in snapshot["tableau"]],
        "score": snapshot["score"],
        "moves": snapshot["moves"],
        "elapsed_seconds": max(0, int(time.monotonic() - snapshot["started_at"] - snapshot["paused_duration"])),
        "pause_started": None,
    }


def snapshot_from_data(data: dict[str, Any]) -> dict[str, Any]:
    elapsed_seconds = int(data.get("elapsed_seconds", 0))
    return {
        "stock": [card_from_data(card) for card in data.get("stock", [])],
        "waste": [card_from_data(card) for card in data.get("waste", [])],
        "foundations": [[card_from_data(card) for card in pile] for pile in data.get("foundations", [])],
        "tableau": [[card_from_data(card) for card in pile] for pile in data.get("tableau", [])],
        "score": int(data.get("score", 0)),
        "moves": int(data.get("moves", 0)),
        "started_at": time.monotonic() - elapsed_seconds,
        "paused_duration": 0.0,
        "pause_started": None,
    }


def save_game(game: SolitaireGame) -> None:
    try:
        SAVE_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "seed": game.seed,
            "snapshot": snapshot_to_data(game.snapshot()),
            "undo_stack": [
                {"description": record.description, "snapshot": snapshot_to_data(record.snapshot)}
                for record in game.undo_stack
            ],
        }
        SAVE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception as exc:
        logging.warning("Could not save game: %s", exc)


def load_game() -> SolitaireGame | None:
    try:
        if not SAVE_PATH.exists():
            return None
        data = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
        game = SolitaireGame(data.get("seed"), auto_reset=False)
        game.restore(snapshot_from_data(data["snapshot"]))
        game.undo_stack = [
            MoveRecord(snapshot_from_data(record["snapshot"]), str(record.get("description", "undo")))
            for record in data.get("undo_stack", [])
        ]
        return game
    except Exception as exc:
        logging.warning("Could not load game: %s", exc)
        return None


def has_saved_game() -> bool:
    return SAVE_PATH.exists()


def clear_saved_game() -> None:
    try:
        SAVE_PATH.unlink(missing_ok=True)
    except Exception as exc:
        logging.warning("Could not clear saved game: %s", exc)
