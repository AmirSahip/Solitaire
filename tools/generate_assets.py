from __future__ import annotations

import array
import math
import struct
import wave
import zlib
from pathlib import Path

import pygame


ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SOUNDS = ASSETS / "audio"
SUITS = {"clubs": "\u2663", "diamonds": "\u2666", "hearts": "\u2665", "spades": "\u2660"}
RANKS = {1: "A", 11: "J", 12: "Q", 13: "K"}


def main() -> None:
    pygame.init()
    for folder in [
        ASSETS / "cards",
        ASSETS / "card_backs",
        ASSETS / "suits",
        ASSETS / "backgrounds",
        ASSETS / "icons",
        SOUNDS,
    ]:
        folder.mkdir(parents=True, exist_ok=True)
    generate_suits()
    generate_card_backs()
    generate_cards()
    generate_backgrounds()
    generate_icon()
    generate_audio()
    pygame.quit()


def generate_suits() -> None:
    font = pygame.font.SysFont("segoeuisymbol", 96, bold=True)
    for suit, symbol in SUITS.items():
        color = (190, 30, 45) if suit in {"diamonds", "hearts"} else (20, 24, 26)
        surface = pygame.Surface((128, 128), pygame.SRCALPHA)
        image = font.render(symbol, True, color)
        surface.blit(image, image.get_rect(center=(64, 64)))
        pygame.image.save(surface, ASSETS / "suits" / f"{suit}.png")


def generate_card_backs() -> None:
    palettes = {
        "blue": ((32, 70, 155), (180, 207, 250)),
        "red": ((144, 32, 46), (255, 194, 194)),
        "emerald": ((20, 115, 87), (184, 235, 210)),
    }
    for name, (base, line) in palettes.items():
        surface = pygame.Surface((240, 336), pygame.SRCALPHA)
        rounded(surface, surface.get_rect(), (248, 248, 242), 18)
        inner = pygame.Rect(12, 12, 216, 312)
        rounded(surface, inner, base, 14)
        for x in range(24, 216, 24):
            pygame.draw.line(surface, line, (x, 24), (x + 64, 312), 2)
            pygame.draw.line(surface, line, (x + 64, 24), (x, 312), 2)
        pygame.draw.rect(surface, line, inner.inflate(-22, -22), 4, border_radius=10)
        pygame.image.save(surface, ASSETS / "card_backs" / f"{name}.png")


def generate_cards() -> None:
    rank_font = pygame.font.SysFont("segoeui", 48, bold=True)
    suit_font = pygame.font.SysFont("segoeuisymbol", 44, bold=True)
    center_font = pygame.font.SysFont("segoeuisymbol", 126, bold=True)
    for suit, symbol in SUITS.items():
        color = (190, 30, 45) if suit in {"diamonds", "hearts"} else (20, 24, 26)
        for rank in range(1, 14):
            surface = pygame.Surface((240, 336), pygame.SRCALPHA)
            rounded(surface, surface.get_rect(), (250, 249, 243), 18)
            pygame.draw.rect(surface, (207, 213, 205), surface.get_rect().inflate(-1, -1), 2, border_radius=18)
            label = RANKS.get(rank, str(rank))
            draw_corner(surface, label, symbol, color, rank_font, suit_font, False)
            draw_corner(surface, label, symbol, color, rank_font, suit_font, True)
            center = center_font.render(symbol, True, color)
            surface.blit(center, center.get_rect(center=(120, 168)))
            pygame.image.save(surface, ASSETS / "cards" / f"{suit}_{rank}.png")


def generate_backgrounds() -> None:
    backgrounds = {
        "green_felt": ((24, 93, 72), (40, 125, 96)),
        "midnight": ((28, 43, 63), (52, 76, 108)),
        "royal": ((58, 31, 96), (89, 62, 132)),
    }
    for name, (a, b) in backgrounds.items():
        surface = pygame.Surface((1024, 768))
        for y in range(768):
            t = y / 767
            color = tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))
            pygame.draw.line(surface, color, (0, y), (1024, y))
        for x in range(0, 1024, 18):
            pygame.draw.line(surface, tuple(min(255, c + 12) for c in a), (x, 0), (x + 360, 768), 1)
        pygame.image.save(surface, ASSETS / "backgrounds" / f"{name}.png")


def generate_icon() -> None:
    surface = pygame.Surface((256, 256), pygame.SRCALPHA)
    rounded(surface, pygame.Rect(28, 24, 150, 210), (250, 249, 243), 20)
    pygame.draw.rect(surface, (28, 35, 38), pygame.Rect(28, 24, 150, 210), 5, border_radius=20)
    font = pygame.font.SysFont("segoeuisymbol", 120, bold=True)
    heart = font.render("\u2665", True, (190, 30, 45))
    surface.blit(heart, heart.get_rect(center=(103, 126)))
    pygame.draw.circle(surface, (255, 214, 89), (178, 184), 46)
    pygame.draw.circle(surface, (30, 105, 82), (178, 184), 36)
    pygame.image.save(surface, ASSETS / "icons" / "solitaire.png")
    write_png_ico(surface, ASSETS / "icons" / "solitaire.ico")


def generate_audio() -> None:
    tones = {
        "move.wav": (520, 0.06),
        "draw.wav": (360, 0.05),
        "illegal.wav": (150, 0.08),
        "win.wav": (740, 0.28),
        "music.wav": (220, 3.0),
    }
    for name, (frequency, duration) in tones.items():
        write_wav(SOUNDS / name, frequency, duration, wobble=name == "music.wav")


def draw_corner(surface: pygame.Surface, rank: str, suit: str, color: tuple[int, int, int], rank_font: pygame.font.Font, suit_font: pygame.font.Font, rotated: bool) -> None:
    rank_image = rank_font.render(rank, True, color)
    suit_image = suit_font.render(suit, True, color)
    corner = pygame.Surface((64, 92), pygame.SRCALPHA)
    corner.blit(rank_image, rank_image.get_rect(midtop=(32, 0)))
    corner.blit(suit_image, suit_image.get_rect(midtop=(32, 42)))
    if rotated:
        corner = pygame.transform.rotate(corner, 180)
        surface.blit(corner, (166, 234))
    else:
        surface.blit(corner, (10, 10))


def rounded(surface: pygame.Surface, rect: pygame.Rect, color: tuple[int, int, int], radius: int) -> None:
    pygame.draw.rect(surface, color, rect, border_radius=radius)


def write_wav(path: Path, frequency: float, duration: float, wobble: bool = False) -> None:
    sample_rate = 44100
    sample_count = int(sample_rate * duration)
    samples = array.array("h")
    for index in range(sample_count):
        t = index / sample_rate
        freq = frequency + (math.sin(t * math.tau * 4) * 18 if wobble else 0)
        envelope = min(1.0, index / 1000) * min(1.0, (sample_count - index) / 2500)
        value = int(math.sin(t * math.tau * freq) * 10000 * envelope)
        samples.append(value)
        samples.append(value)
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(2)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        audio.writeframes(samples.tobytes())


def write_png_ico(surface: pygame.Surface, path: Path) -> None:
    size = 256
    image = pygame.transform.smoothscale(surface, (size, size))
    png = surface_to_png_bytes(image)
    header = struct.pack("<HHH", 0, 1, 1)
    directory = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), 22)
    path.write_bytes(header + directory + png)


def surface_to_png_bytes(surface: pygame.Surface) -> bytes:
    width, height = surface.get_size()
    rgba = pygame.image.tostring(surface, "RGBA")

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        raw.extend(rgba[y * stride : (y + 1) * stride])
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


if __name__ == "__main__":
    main()
