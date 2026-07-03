from __future__ import annotations

import logging
from pathlib import Path

import pygame

from .constants import ASSETS_DIR


class AssetManager:
    def __init__(self) -> None:
        self.card_backs = self._load_group(ASSETS_DIR / "card_backs")
        self.backgrounds = self._load_group(ASSETS_DIR / "backgrounds")
        self.suits = self._load_group(ASSETS_DIR / "suits")
        self.icon_path = ASSETS_DIR / "icons" / "solitaire.ico"
        self.window_icon_path = ASSETS_DIR / "icons" / "solitaire.png"

    def background(self, name: str, size: tuple[int, int]) -> pygame.Surface | None:
        image = self.backgrounds.get(name)
        if image is None:
            return None
        return pygame.transform.smoothscale(image, size)

    def card_back(self, name: str, size: tuple[int, int]) -> pygame.Surface | None:
        image = self.card_backs.get(name)
        if image is None:
            return None
        return pygame.transform.smoothscale(image, size)

    def _load_group(self, folder: Path) -> dict[str, pygame.Surface]:
        assets: dict[str, pygame.Surface] = {}
        if not folder.exists():
            return assets
        for path in folder.glob("*.png"):
            try:
                assets[path.stem] = pygame.image.load(str(path)).convert_alpha()
            except Exception as exc:
                logging.warning("Could not load asset %s: %s", path, exc)
        return assets
