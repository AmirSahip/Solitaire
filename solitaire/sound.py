from __future__ import annotations

import array
import math
import logging

import pygame

from .constants import SOUNDS_DIR
from .settings import Settings


class SoundManager:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.enabled = False
        self.effects: dict[str, pygame.mixer.Sound] = {}
        try:
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            self.enabled = True
            self.effects = {
                "move": self._load_or_tone("move.wav", 520, 0.05),
                "illegal": self._load_or_tone("illegal.wav", 150, 0.06),
                "draw": self._load_or_tone("draw.wav", 360, 0.04),
                "win": self._load_or_tone("win.wav", 740, 0.18),
            }
            self.set_volume()
            if self.settings.music_enabled:
                self.start_music()
        except Exception as exc:
            logging.warning("Sound disabled: %s", exc)

    def play(self, name: str) -> None:
        if self.enabled and self.settings.sound_enabled and name in self.effects:
            self.effects[name].play()

    def start_music(self) -> None:
        if not self.enabled:
            return
        music = self._load_or_tone("music.wav", 220, 2.4, wobble=True)
        music.set_volume(self.settings.music_volume)
        music.play(loops=-1)
        self.effects["music"] = music

    def stop_music(self) -> None:
        music = self.effects.get("music")
        if music:
            music.stop()

    def set_volume(self) -> None:
        if not self.enabled:
            return
        self.settings.clamp()
        for name, effect in self.effects.items():
            effect.set_volume(self.settings.music_volume if name == "music" else self.settings.sound_volume)

    def _tone(self, frequency: float, duration: float, wobble: bool = False) -> pygame.mixer.Sound:
        sample_rate = 44100
        sample_count = int(sample_rate * duration)
        samples = array.array("h")
        for index in range(sample_count):
            t = index / sample_rate
            freq = frequency + (math.sin(t * math.tau * 3) * 18 if wobble else 0)
            envelope = min(1.0, index / 800) * min(1.0, (sample_count - index) / 1400)
            value = int(math.sin(t * math.tau * freq) * 9000 * envelope)
            samples.append(value)
            samples.append(value)
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def _load_or_tone(self, filename: str, frequency: float, duration: float, wobble: bool = False) -> pygame.mixer.Sound:
        path = SOUNDS_DIR / filename
        if path.exists():
            try:
                return pygame.mixer.Sound(str(path))
            except Exception as exc:
                logging.warning("Could not load sound %s: %s", path, exc)
        return self._tone(frequency, duration, wobble)
