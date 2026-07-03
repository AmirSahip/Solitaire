from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass

from .constants import SETTINGS_PATH


@dataclass(slots=True)
class Settings:
    fullscreen: bool = False
    window_width: int = 1280
    window_height: int = 820
    sound_volume: float = 0.55
    music_volume: float = 0.25
    music_enabled: bool = True
    sound_enabled: bool = True
    card_back: str = "blue"
    background: str = "green_felt"
    animation_speed: float = 1.0
    draw_count: int = 1

    @classmethod
    def load(cls) -> "Settings":
        try:
            if SETTINGS_PATH.exists():
                data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
                settings = cls(**{**asdict(cls()), **data})
                settings.clamp()
                return settings
        except Exception as exc:
            logging.warning("Could not load settings: %s", exc)
        return cls()

    def save(self) -> None:
        try:
            SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
            SETTINGS_PATH.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        except Exception as exc:
            logging.warning("Could not save settings: %s", exc)

    def clamp(self) -> None:
        self.sound_volume = max(0.0, min(1.0, self.sound_volume))
        self.music_volume = max(0.0, min(1.0, self.music_volume))
        self.animation_speed = max(0.5, min(2.0, self.animation_speed))
        self.draw_count = 3 if self.draw_count == 3 else 1
        self.window_width = max(960, int(self.window_width))
        self.window_height = max(640, int(self.window_height))
