from __future__ import annotations

from pathlib import Path
import os
import sys

APP_TITLE = "Solitaire"
MIN_WINDOW_SIZE = (960, 640)
DEFAULT_WINDOW_SIZE = (1280, 820)
FPS = 60

ROOT_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
PROJECT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
SOUNDS_DIR = ASSETS_DIR / "audio"
USER_DATA_DIR = Path(os.environ.get("APPDATA", PROJECT_DIR)) / "Solitaire"
SETTINGS_PATH = USER_DATA_DIR / "settings.json"
SAVE_PATH = USER_DATA_DIR / "savegame.json"
STATS_PATH = USER_DATA_DIR / "statistics.json"
LOG_PATH = USER_DATA_DIR / "solitaire.log"

CARD_ASPECT_RATIO = 1.4
TABLEAU_COUNT = 7
FOUNDATION_COUNT = 4
SUITS = ("clubs", "diamonds", "hearts", "spades")
RANKS = tuple(range(1, 14))
RED_SUITS = {"diamonds", "hearts"}
BLACK_SUITS = {"clubs", "spades"}

BASE_MOVE_SCORE = 5
FOUNDATION_SCORE = 10
FLIP_SCORE = 5
WASTE_TO_TABLEAU_SCORE = 5
UNDO_PENALTY = -2
