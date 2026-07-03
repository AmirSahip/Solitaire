from __future__ import annotations

import os

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from solitaire.card import Card
from solitaire.ui import SolitaireApp


def make_app() -> SolitaireApp:
    app = SolitaireApp()
    app.screen = pygame.display.set_mode((960, 640))
    return app


def test_twenty_card_tableau_column_fits_inside_window() -> None:
    app = make_app()
    try:
        layout = app._layout()
        pile = app.game.tableau[0]
        pile.cards = [Card("spades" if index % 2 == 0 else "hearts", 13 - index % 13, True) for index in range(20)]

        last_rect = app._card_rect(pile, len(pile.cards) - 1, layout)
        assert last_rect.bottom <= layout.height - layout.bottom_margin
    finally:
        pygame.quit()


def test_every_card_in_long_column_has_clickable_exposed_area() -> None:
    app = make_app()
    try:
        layout = app._layout()
        pile = app.game.tableau[0]
        pile.cards = [Card("spades" if index % 2 == 0 else "hearts", 13 - index % 13, True) for index in range(20)]

        for index in range(len(pile.cards)):
            hit_rect = app._tableau_card_hit_rect(pile, index, layout)
            assert hit_rect.height >= 1
            found_pile, found_index = app._hit_test(pygame.Vector2(hit_rect.center), layout)
            assert found_pile is pile
            assert found_index == index
    finally:
        pygame.quit()


def test_face_down_cards_compress_more_than_face_up_cards() -> None:
    app = make_app()
    try:
        layout = app._layout()
        cards = [Card("clubs", 13 - index % 13, index >= 10) for index in range(20)]
        gaps = app._tableau_gaps(cards, layout)
        face_down_gaps = gaps[:10]
        face_up_gaps = gaps[10:]

        assert max(face_down_gaps) <= min(face_up_gaps)
        assert sum(gaps) + layout.card_h <= layout.height - layout.bottom_margin - layout.tableau_y
    finally:
        pygame.quit()


def test_short_column_restores_normal_spacing() -> None:
    app = make_app()
    try:
        layout = app._layout()
        short_cards = [Card("spades" if index % 2 == 0 else "hearts", 13 - index, True) for index in range(4)]
        long_cards = [Card("spades" if index % 2 == 0 else "hearts", 13 - index % 13, True) for index in range(20)]

        assert app._tableau_gaps(short_cards, layout) == [layout.face_up_gap] * 3
        assert min(app._tableau_gaps(long_cards, layout)) < layout.face_up_gap
    finally:
        pygame.quit()


def test_drag_can_start_from_each_pickable_card_in_long_column() -> None:
    app = make_app()
    try:
        layout = app._layout()
        pile = app.game.tableau[0]
        face_down = [Card("clubs", 2 + index, False) for index in range(7)]
        face_up = [
            Card("spades" if index % 2 == 0 else "hearts", 13 - index, True)
            for index in range(13)
        ]
        pile.cards = [*face_down, *face_up]

        for index in range(7, len(pile.cards)):
            hit_rect = app._tableau_card_hit_rect(pile, index, layout)
            app._mouse_down(pygame.Vector2(hit_rect.center))
            assert app.drag is not None
            assert app.drag.source is pile
            assert app.drag.card_index == index
            app.drag = None
            app.last_click_time = 0
            app.last_click_pile = None
    finally:
        pygame.quit()
