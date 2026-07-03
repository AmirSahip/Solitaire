from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass

from .constants import STATS_PATH


@dataclass(slots=True)
class Statistics:
    games_started: int = 0
    games_won: int = 0
    best_score: int = 0
    best_time: int | None = None
    fewest_moves: int | None = None
    total_moves: int = 0
    total_play_seconds: int = 0

    @classmethod
    def load(cls) -> "Statistics":
        try:
            if STATS_PATH.exists():
                data = json.loads(STATS_PATH.read_text(encoding="utf-8"))
                return cls(**{**asdict(cls()), **data})
        except Exception as exc:
            logging.warning("Could not load statistics: %s", exc)
        return cls()

    def save(self) -> None:
        try:
            STATS_PATH.parent.mkdir(parents=True, exist_ok=True)
            STATS_PATH.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        except Exception as exc:
            logging.warning("Could not save statistics: %s", exc)

    def record_game_started(self) -> None:
        self.games_started += 1

    def record_win(self, score: int, moves: int, elapsed_seconds: int) -> None:
        self.games_won += 1
        self.best_score = max(self.best_score, score)
        self.best_time = elapsed_seconds if self.best_time is None else min(self.best_time, elapsed_seconds)
        self.fewest_moves = moves if self.fewest_moves is None else min(self.fewest_moves, moves)
        self.total_moves += moves
        self.total_play_seconds += elapsed_seconds
