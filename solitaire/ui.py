from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum

import pygame

from .assets import AssetManager
from .card import Card
from .constants import APP_TITLE, CARD_ASPECT_RATIO, DEFAULT_WINDOW_SIZE, FPS, MIN_WINDOW_SIZE
from .game import MoveHint, MoveResult, SolitaireGame
from .persistence import clear_saved_game, has_saved_game, load_game, save_game
from .pile import Pile, PileKind
from .settings import Settings
from .sound import SoundManager
from .statistics import Statistics


Color = tuple[int, int, int]


class AppState(str, Enum):
    MENU = "menu"
    PLAYING = "playing"
    SETTINGS = "settings"
    STATS = "stats"
    HELP = "help"
    PAUSED = "paused"


@dataclass(slots=True)
class Layout:
    width: int
    height: int
    card_w: int
    card_h: int
    gap: int
    margin: int
    top_y: int
    tableau_y: int
    bottom_margin: int
    face_up_gap: int
    face_down_gap: int
    min_face_up_gap: int
    min_face_down_gap: int


@dataclass(slots=True)
class DragState:
    source: Pile
    card_index: int
    cards: list[Card]
    offset: pygame.Vector2
    pos: pygame.Vector2
    mouse_start: pygame.Vector2


@dataclass(slots=True)
class Animation:
    cards: list[Card]
    start: pygame.Vector2
    end: pygame.Vector2
    gaps: list[int]
    elapsed: float = 0.0
    duration: float = 0.16

    def position(self) -> pygame.Vector2:
        t = min(1.0, self.elapsed / self.duration)
        eased = 1 - (1 - t) * (1 - t)
        return self.start.lerp(self.end, eased)

    def done(self) -> bool:
        return self.elapsed >= self.duration


@dataclass(slots=True)
class Button:
    label: str
    rect: pygame.Rect
    action: str
    enabled: bool = True


class SolitaireApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption(APP_TITLE)
        self.settings = Settings.load()
        flags = pygame.RESIZABLE | (pygame.FULLSCREEN if self.settings.fullscreen else 0)
        size = (self.settings.window_width, self.settings.window_height)
        self.screen = pygame.display.set_mode(size, flags)
        self.assets = AssetManager()
        if self.assets.window_icon_path.exists():
            pygame.display.set_icon(pygame.image.load(str(self.assets.window_icon_path)))
        self.clock = pygame.time.Clock()
        self.game = SolitaireGame()
        self.statistics = Statistics.load()
        self.sound = SoundManager(self.settings)
        self.running = True
        self.state = AppState.MENU
        self.drag: DragState | None = None
        self.animations: list[Animation] = []
        self.hidden_until_animation: set[str] = set()
        self.hint: MoveHint | None = None
        self.hint_timer = 0.0
        self.auto_complete = False
        self.win_recorded = False
        self.last_click_time = 0
        self.last_click_pile: tuple[PileKind, int] | None = None
        self.buttons: list[Button] = []
        self.font = pygame.font.SysFont("segoeui", 20)
        self.big_font = pygame.font.SysFont("segoeui", 44, bold=True)
        self.title_font = pygame.font.SysFont("segoeui", 66, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 16)

    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(FPS if self.state == AppState.PLAYING or self.animations else 30) / 1000.0
            self._handle_events()
            self._update(dt)
            self._draw()
        self._autosave()
        self._remember_window_size()
        self.settings.save()
        self.statistics.save()
        pygame.quit()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.VIDEORESIZE:
                width = max(MIN_WINDOW_SIZE[0], event.w)
                height = max(MIN_WINDOW_SIZE[1], event.h)
                self.screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
                self._remember_window_size()
            elif event.type == pygame.KEYDOWN:
                self._handle_key(event)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.state != AppState.PLAYING:
                    self._handle_button_click(pygame.Vector2(event.pos))
                else:
                    self._mouse_down(pygame.Vector2(event.pos))
            elif self.state == AppState.PLAYING:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self._mouse_down(pygame.Vector2(event.pos))
                elif event.type == pygame.MOUSEMOTION and self.drag:
                    layout = self._layout()
                    self.drag.pos = self._clamp_drag_position(pygame.Vector2(event.pos) - self.drag.offset, self.drag.cards, layout)
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    self._mouse_up(pygame.Vector2(event.pos))

    def _handle_key(self, event: pygame.event.Event) -> None:
        ctrl = bool(event.mod & pygame.KMOD_CTRL)
        if event.key == pygame.K_ESCAPE or event.key == pygame.K_p:
            if self.state in {AppState.PLAYING, AppState.PAUSED}:
                self._toggle_pause()
            elif self.state != AppState.MENU:
                self.state = AppState.MENU
        elif event.key == pygame.K_F11:
            self._toggle_fullscreen()
        elif ctrl and event.key == pygame.K_z:
            if self.state == AppState.PLAYING and self.game.undo():
                self._clear_transient_card_state()
                self._autosave()
                self.sound.play("move")
        elif event.key == pygame.K_n:
            self._new_game()
        elif event.key == pygame.K_r:
            if self.state == AppState.PLAYING:
                self.game.restart()
                self._clear_transient_card_state()
                self._autosave()
        elif event.key == pygame.K_h:
            if self.state == AppState.PLAYING:
                self.hint = self.game.find_hint()
                self.hint_timer = 3.0
        elif event.key == pygame.K_a:
            if self.state == AppState.PLAYING:
                self.auto_complete = True
        elif event.key == pygame.K_s:
            self.state = AppState.SETTINGS
        elif event.key in (pygame.K_PLUS, pygame.K_EQUALS):
            self.settings.sound_volume += 0.05
            self.settings.music_volume += 0.03
            self.sound.set_volume()
            self.settings.save()
        elif event.key in (pygame.K_MINUS, pygame.K_UNDERSCORE):
            self.settings.sound_volume -= 0.05
            self.settings.music_volume -= 0.03
            self.sound.set_volume()
            self.settings.save()

    def _update(self, dt: float) -> None:
        self.hint_timer = max(0.0, self.hint_timer - dt)
        if self.hint_timer == 0:
            self.hint = None
        for animation in self.animations:
            animation.elapsed += dt
        active: list[Animation] = []
        for animation in self.animations:
            if animation.done():
                for card in animation.cards:
                    self.hidden_until_animation.discard(card.id)
            else:
                active.append(animation)
        self.animations = active
        if self.auto_complete and self.state == AppState.PLAYING:
            if self.game.auto_complete_step():
                self.sound.play("move")
                self._autosave()
            else:
                self.auto_complete = False
        self.game.set_paused(self.state != AppState.PLAYING)
        if self.game.is_won() and not self.win_recorded:
            self.win_recorded = True
            self.statistics.record_win(self.game.score, self.game.moves, self.game.elapsed_seconds())
            self.statistics.save()
            clear_saved_game()

    def _draw(self) -> None:
        layout = self._layout()
        self.screen.fill((30, 105, 82))
        self._draw_table_felt(layout)
        if self.state == AppState.MENU:
            self._draw_main_menu(layout)
        elif self.state == AppState.SETTINGS:
            self._draw_settings(layout)
        elif self.state == AppState.STATS:
            self._draw_statistics(layout)
        elif self.state == AppState.HELP:
            self._draw_help(layout)
        else:
            self._draw_header(layout)
            self._draw_piles(layout)
            self._draw_animations(layout)
            if self.drag:
                self._draw_drag(layout)
            if self.state == AppState.PAUSED:
                self._draw_pause_menu(layout)
            if self.game.is_won():
                self._draw_overlay("You won!", "N starts a new random game")
        pygame.display.flip()

    def _layout(self) -> Layout:
        width, height = self.screen.get_size()
        margin = max(18, width // 45)
        gap = max(12, width // 80)
        card_w = min((width - margin * 2 - gap * 6) // 7, 130)
        card_h = int(card_w * CARD_ASPECT_RATIO)
        return Layout(
            width=width,
            height=height,
            card_w=card_w,
            card_h=card_h,
            gap=gap,
            margin=margin,
            top_y=88,
            tableau_y=260,
            bottom_margin=max(14, height // 45),
            face_up_gap=max(30, card_h // 4),
            face_down_gap=max(16, card_h // 9),
            min_face_up_gap=max(8, card_h // 18),
            min_face_down_gap=max(5, card_h // 30),
        )

    def _pile_rect(self, pile: Pile, layout: Layout) -> pygame.Rect:
        x = layout.margin + pile.index * (layout.card_w + layout.gap)
        if pile.kind == PileKind.STOCK:
            return pygame.Rect(layout.margin, layout.top_y, layout.card_w, layout.card_h)
        if pile.kind == PileKind.WASTE:
            return pygame.Rect(layout.margin + layout.card_w + layout.gap, layout.top_y, layout.card_w, layout.card_h)
        if pile.kind == PileKind.FOUNDATION:
            fx = layout.width - layout.margin - (4 - pile.index) * layout.card_w - (3 - pile.index) * layout.gap
            return pygame.Rect(fx, layout.top_y, layout.card_w, layout.card_h)
        return pygame.Rect(x, layout.tableau_y, layout.card_w, layout.card_h)

    def _card_rect(self, pile: Pile, card_index: int, layout: Layout) -> pygame.Rect:
        rect = self._pile_rect(pile, layout)
        if pile.kind == PileKind.TABLEAU:
            rect.y += self._tableau_offsets(pile, layout)[card_index]
        return rect

    def _tableau_offsets(self, pile: Pile, layout: Layout) -> list[int]:
        if pile.kind != PileKind.TABLEAU or not pile.cards:
            return []

        gaps = self._tableau_gaps(pile.cards, layout)
        offsets = [0]
        for gap in gaps:
            offsets.append(offsets[-1] + gap)
        return offsets

    def _tableau_gaps(self, cards: list[Card], layout: Layout) -> list[int]:
        if len(cards) <= 1:
            return []

        normal = [layout.face_up_gap if card.face_up else layout.face_down_gap for card in cards[:-1]]
        available = self._available_tableau_offset(layout)
        if sum(normal) <= available:
            return normal

        minimum = [layout.min_face_up_gap if card.face_up else layout.min_face_down_gap for card in cards[:-1]]
        minimum_total = sum(minimum)
        if minimum_total >= available:
            return self._scale_gaps_to_fit(minimum, available)

        compressible = sum(normal_gap - min_gap for normal_gap, min_gap in zip(normal, minimum))
        pressure = (sum(normal) - available) / compressible
        return [
            max(min_gap, int(round(normal_gap - (normal_gap - min_gap) * pressure)))
            for normal_gap, min_gap in zip(normal, minimum)
        ]

    def _scale_gaps_to_fit(self, gaps: list[int], available: int) -> list[int]:
        if not gaps:
            return []
        if available <= 0:
            return [1 for _ in gaps]
        scaled = [max(1, int(gap * available / sum(gaps))) for gap in gaps]
        while sum(scaled) > available:
            index = max(range(len(scaled)), key=scaled.__getitem__)
            scaled[index] -= 1
        while sum(scaled) < available:
            index = min(range(len(scaled)), key=scaled.__getitem__)
            scaled[index] += 1
        return scaled

    def _available_tableau_offset(self, layout: Layout) -> int:
        bottom_limit = layout.height - layout.bottom_margin
        return max(0, bottom_limit - layout.tableau_y - layout.card_h)

    def _tableau_column_height(self, pile: Pile, layout: Layout) -> int:
        if not pile.cards:
            return layout.card_h
        offsets = self._tableau_offsets(pile, layout)
        return offsets[-1] + layout.card_h

    def _drag_gaps(self, cards: list[Card], layout: Layout) -> list[int]:
        gaps = [layout.face_up_gap if card.face_up else layout.face_down_gap for card in cards[:-1]]
        max_total = max(0, layout.height - layout.bottom_margin - layout.card_h)
        if sum(gaps) <= max_total:
            return gaps
        return self._scale_gaps_to_fit(gaps, max_total)

    def _draw_table_felt(self, layout: Layout) -> None:
        background = self.assets.background(self.settings.background, (layout.width, layout.height))
        if background:
            self.screen.blit(background, (0, 0))
        else:
            self.screen.fill((30, 105, 82))
        pygame.draw.rect(self.screen, (24, 92, 73), (0, 0, layout.width, 76))
        pygame.draw.line(self.screen, (61, 143, 113), (0, 76), (layout.width, 76), 2)

    def _draw_header(self, layout: Layout) -> None:
        elapsed = self.game.elapsed_seconds()
        time_text = f"{elapsed // 60:02}:{elapsed % 60:02}"
        label = f"Score {self.game.score}    Moves {self.game.moves}    Time {time_text}"
        title = self.font.render(label, True, (238, 246, 239))
        self.screen.blit(title, (layout.margin, 24))
        controls = self.small_font.render("H hint  A auto  Ctrl+Z undo  R restart  N new  F11 full", True, (198, 224, 211))
        self.screen.blit(controls, (layout.width - controls.get_width() - layout.margin, 29))

    def _draw_piles(self, layout: Layout) -> None:
        for pile in [self.game.stock, self.game.waste, *self.game.foundations, *self.game.tableau]:
            rect = self._pile_rect(pile, layout)
            self._draw_placeholder(rect, pile)
            for index, card in enumerate(pile.cards):
                if self.drag and pile is self.drag.source and index >= self.drag.card_index:
                    continue
                if card.id in self.hidden_until_animation:
                    continue
                if pile.kind != PileKind.TABLEAU and index != len(pile.cards) - 1:
                    continue
                self._draw_card(card, self._card_rect(pile, index, layout), highlight=self._is_hint_card(pile, index))

    def _draw_animations(self, layout: Layout) -> None:
        for animation in self.animations:
            pos = animation.position()
            y_offset = 0
            for index, card in enumerate(animation.cards):
                rect = pygame.Rect(int(pos.x), int(pos.y + y_offset), layout.card_w, layout.card_h)
                self._draw_card(card, rect, highlight=True)
                if index < len(animation.gaps):
                    y_offset += animation.gaps[index]

    def _draw_drag(self, layout: Layout) -> None:
        assert self.drag
        y_offset = 0
        gaps = self._drag_gaps(self.drag.cards, layout)
        for index, card in enumerate(self.drag.cards):
            rect = pygame.Rect(int(self.drag.pos.x), int(self.drag.pos.y + y_offset), layout.card_w, layout.card_h)
            self._draw_card(card, rect, highlight=True)
            if index < len(gaps):
                y_offset += gaps[index]

    def _draw_placeholder(self, rect: pygame.Rect, pile: Pile) -> None:
        pygame.draw.rect(self.screen, (18, 77, 62), rect, border_radius=8)
        pygame.draw.rect(self.screen, (75, 155, 126), rect, 2, border_radius=8)
        text = "A" if pile.kind == PileKind.FOUNDATION else ""
        if pile.kind == PileKind.STOCK and not pile.cards:
            text = "Empty"
        if text:
            image = self.small_font.render(text, True, (142, 197, 174))
            self.screen.blit(image, image.get_rect(center=rect.center))

    def _draw_card(self, card: Card, rect: pygame.Rect, highlight: bool = False) -> None:
        shadow = rect.move(0, 4)
        pygame.draw.rect(self.screen, (13, 54, 47), shadow, border_radius=8)
        if not card.face_up:
            back = self.assets.card_back(self.settings.card_back, (rect.w, rect.h))
            if back:
                self.screen.blit(back, rect)
            else:
                pygame.draw.rect(self.screen, (48, 91, 174), rect, border_radius=8)
                pygame.draw.rect(self.screen, (178, 205, 245), rect.inflate(-18, -18), 2, border_radius=5)
            return
        pygame.draw.rect(self.screen, (250, 249, 243), rect, border_radius=8)
        pygame.draw.rect(self.screen, (255, 214, 89) if highlight else (207, 213, 205), rect, 3 if highlight else 1, border_radius=8)
        color: Color = (182, 36, 49) if card.color == "red" else (28, 35, 38)
        self._draw_card_corner(card, rect, color, top=True)
        self._draw_card_corner(card, rect, color, top=False)
        self._draw_center_suit(card, rect, color)

    def _draw_card_corner(self, card: Card, rect: pygame.Rect, color: Color, top: bool) -> None:
        rank_font = pygame.font.SysFont("segoeui", max(18, rect.w // 4), bold=True)
        suit_font = pygame.font.SysFont("segoeuisymbol", max(16, rect.w // 5), bold=True)
        rank = rank_font.render(card.rank_label, True, color)
        suit = suit_font.render(card.suit_symbol, True, color)
        pad_x = max(7, rect.w // 13)
        pad_y = max(7, rect.h // 18)
        column_w = max(rank.get_width(), suit.get_width())
        if top:
            x = rect.x + pad_x
            y = rect.y + pad_y
            self.screen.blit(rank, rank.get_rect(midtop=(x + column_w // 2, y)))
            self.screen.blit(suit, suit.get_rect(midtop=(x + column_w // 2, y + rank.get_height() - 2)))
            return

        x = rect.right - pad_x - column_w
        y = rect.bottom - pad_y - rank.get_height() - suit.get_height() + 2
        rotated_rank = pygame.transform.rotate(rank, 180)
        rotated_suit = pygame.transform.rotate(suit, 180)
        self.screen.blit(rotated_suit, rotated_suit.get_rect(midtop=(x + column_w // 2, y)))
        self.screen.blit(rotated_rank, rotated_rank.get_rect(midtop=(x + column_w // 2, y + suit.get_height() - 2)))

    def _draw_center_suit(self, card: Card, rect: pygame.Rect, color: Color) -> None:
        size = max(42, min(96, int(rect.w * 0.58)))
        font = pygame.font.SysFont("segoeuisymbol", size, bold=True)
        symbol = font.render(card.suit_symbol, True, color)
        self.screen.blit(symbol, symbol.get_rect(center=rect.center))

    def _draw_overlay(self, title: str, subtitle: str) -> None:
        width, height = self.screen.get_size()
        shade = pygame.Surface((width, height), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 115))
        self.screen.blit(shade, (0, 0))
        title_img = self.big_font.render(title, True, (255, 255, 255))
        sub_img = self.font.render(subtitle, True, (224, 238, 231))
        self.screen.blit(title_img, title_img.get_rect(center=(width // 2, height // 2 - 28)))
        self.screen.blit(sub_img, sub_img.get_rect(center=(width // 2, height // 2 + 30)))

    def _draw_main_menu(self, layout: Layout) -> None:
        self.buttons.clear()
        title = self.title_font.render("Solitaire", True, (255, 255, 255))
        self.screen.blit(title, title.get_rect(center=(layout.width // 2, 145)))
        subtitle = self.font.render("Classic Klondike for Windows", True, (214, 235, 225))
        self.screen.blit(subtitle, subtitle.get_rect(center=(layout.width // 2, 202)))
        items = [
            ("New Game", "new_game", True),
            ("Continue", "continue", has_saved_game()),
            ("Statistics", "statistics", True),
            ("Settings", "settings", True),
            ("Help", "help", True),
            ("Exit", "exit", True),
        ]
        self._draw_button_column(items, layout.width // 2, 275)

    def _draw_pause_menu(self, layout: Layout) -> None:
        self._draw_overlay("Paused", "")
        self.buttons.clear()
        items = [
            ("Resume", "resume", True),
            ("New Game", "new_game", True),
            ("Settings", "settings", True),
            ("Main Menu", "menu", True),
            ("Exit", "exit", True),
        ]
        self._draw_button_column(items, layout.width // 2, layout.height // 2 - 60)

    def _draw_settings(self, layout: Layout) -> None:
        self.buttons.clear()
        title = self.big_font.render("Settings", True, (255, 255, 255))
        self.screen.blit(title, title.get_rect(center=(layout.width // 2, 122)))
        rows = [
            f"Music volume: {self.settings.music_volume:.0%}",
            f"Sound volume: {self.settings.sound_volume:.0%}",
            f"Fullscreen: {'On' if self.settings.fullscreen else 'Off'}",
            f"Card back: {self.settings.card_back.title()}",
            f"Background: {self.settings.background.replace('_', ' ').title()}",
            f"Animation speed: {self.settings.animation_speed:.1f}x",
            f"Draw mode: Draw {self.settings.draw_count}",
        ]
        for index, row in enumerate(rows):
            image = self.font.render(row, True, (238, 246, 239))
            self.screen.blit(image, image.get_rect(center=(layout.width // 2, 195 + index * 34)))
        items = [
            ("Music -", "music_down", True),
            ("Music +", "music_up", True),
            ("Sound -", "sound_down", True),
            ("Sound +", "sound_up", True),
            ("Toggle Fullscreen", "toggle_fullscreen", True),
            ("Change Card Back", "card_back", True),
            ("Change Background", "background", True),
            ("Animation Speed", "animation_speed", True),
            ("Draw 1 / Draw 3", "draw_mode", True),
            ("Back", "back", True),
        ]
        self._draw_button_grid(items, layout.width // 2, 460)

    def _draw_statistics(self, layout: Layout) -> None:
        self.buttons.clear()
        title = self.big_font.render("Statistics", True, (255, 255, 255))
        self.screen.blit(title, title.get_rect(center=(layout.width // 2, 132)))
        best_time = "--" if self.statistics.best_time is None else self._format_seconds(self.statistics.best_time)
        fewest = "--" if self.statistics.fewest_moves is None else str(self.statistics.fewest_moves)
        rows = [
            f"Games started: {self.statistics.games_started}",
            f"Games won: {self.statistics.games_won}",
            f"Best score: {self.statistics.best_score}",
            f"Best time: {best_time}",
            f"Fewest moves: {fewest}",
            f"Total play time: {self._format_seconds(self.statistics.total_play_seconds)}",
        ]
        for index, row in enumerate(rows):
            image = self.font.render(row, True, (238, 246, 239))
            self.screen.blit(image, image.get_rect(center=(layout.width // 2, 230 + index * 38)))
        self._draw_button_column([("Back", "back", True)], layout.width // 2, 510)

    def _draw_help(self, layout: Layout) -> None:
        self.buttons.clear()
        title = self.big_font.render("Help", True, (255, 255, 255))
        self.screen.blit(title, title.get_rect(center=(layout.width // 2, 118)))
        rows = [
            "Drag cards to tableau or foundations.",
            "Click stock to draw; click empty stock to recycle waste.",
            "Double-click a card to move it to a foundation when legal.",
            "Ctrl+Z undo   H hint   A auto-complete   F11 fullscreen",
            "Build foundations from Ace to King by suit.",
        ]
        for index, row in enumerate(rows):
            image = self.font.render(row, True, (238, 246, 239))
            self.screen.blit(image, image.get_rect(center=(layout.width // 2, 220 + index * 42)))
        self._draw_button_column([("Back", "back", True)], layout.width // 2, 510)

    def _draw_button_column(self, items: list[tuple[str, str, bool]], center_x: int, start_y: int) -> None:
        for index, (label, action, enabled) in enumerate(items):
            rect = pygame.Rect(0, start_y + index * 58, 260, 44)
            rect.centerx = center_x
            self._draw_button(label, rect, action, enabled)

    def _draw_button_grid(self, items: list[tuple[str, str, bool]], center_x: int, start_y: int) -> None:
        for index, (label, action, enabled) in enumerate(items):
            col = index % 2
            row = index // 2
            rect = pygame.Rect(0, start_y + row * 52, 220, 40)
            rect.centerx = center_x - 120 if col == 0 else center_x + 120
            self._draw_button(label, rect, action, enabled)

    def _draw_button(self, label: str, rect: pygame.Rect, action: str, enabled: bool) -> None:
        mouse = pygame.Vector2(pygame.mouse.get_pos())
        hovered = enabled and rect.collidepoint(mouse)
        fill = (245, 247, 240) if hovered else (221, 231, 223)
        if not enabled:
            fill = (105, 132, 122)
        pygame.draw.rect(self.screen, fill, rect, border_radius=7)
        pygame.draw.rect(self.screen, (26, 63, 54), rect, 2, border_radius=7)
        text = self.font.render(label, True, (24, 43, 39) if enabled else (178, 195, 187))
        self.screen.blit(text, text.get_rect(center=rect.center))
        self.buttons.append(Button(label, rect, action, enabled))

    def _mouse_down(self, pos: pygame.Vector2) -> None:
        layout = self._layout()
        pile, index = self._hit_test(pos, layout)
        if pile is None:
            return
        if pile.kind == PileKind.STOCK:
            result = self.game.draw_stock(self.settings.draw_count)
            if result == MoveResult.RECYCLED:
                self._clear_transient_card_state()
            if result in {MoveResult.OK, MoveResult.RECYCLED}:
                self._autosave()
            self.sound.play("draw" if result in {MoveResult.OK, MoveResult.RECYCLED} else "illegal")
            return
        if index is None or not self.game.can_pick_up(pile, index):
            self.sound.play("illegal")
            return
        now = pygame.time.get_ticks()
        key = (pile.kind, pile.index)
        if now - self.last_click_time < 320 and self.last_click_pile == key:
            result = self.game.auto_move_to_foundation(pile)
            if result != MoveResult.ILLEGAL:
                self._autosave()
            self.sound.play("move" if result != MoveResult.ILLEGAL else "illegal")
            self.last_click_time = 0
            return
        self.last_click_time = now
        self.last_click_pile = key
        rect = self._card_rect(pile, index, layout)
        cards = pile.cards[index:].copy()
        start = self._clamp_drag_position(pygame.Vector2(rect.topleft), cards, layout)
        self.drag = DragState(pile, index, cards, pos - pygame.Vector2(rect.topleft), start, pos)

    def _mouse_up(self, pos: pygame.Vector2) -> None:
        if not self.drag:
            return
        layout = self._layout()
        if pos.distance_to(self.drag.mouse_start) < 8:
            self.drag = None
            return
        dest = self._destination_at(pos, layout)
        result = MoveResult.ILLEGAL
        if dest:
            result = self.game.move_cards(self.drag.source, self.drag.card_index, dest)
        if result == MoveResult.ILLEGAL:
            start = pygame.Vector2(self._card_rect(self.drag.source, self.drag.card_index, layout).topleft)
            self.animations.append(Animation(self.drag.cards, self.drag.pos, start, self._drag_gaps(self.drag.cards, layout), duration=self._animation_duration(0.16)))
            self.sound.play("illegal")
        else:
            assert dest is not None
            final_index = len(dest.cards) - len(self.drag.cards)
            end = pygame.Vector2(self._card_rect(dest, final_index, layout).topleft)
            self.hidden_until_animation.update(card.id for card in self.drag.cards)
            self.animations.append(Animation(self.drag.cards, self.drag.pos, end, self._drag_gaps(self.drag.cards, layout), duration=self._animation_duration(0.12)))
            self.sound.play("win" if result == MoveResult.WON else "move")
            self._autosave()
        self.drag = None

    def _hit_test(self, pos: pygame.Vector2, layout: Layout) -> tuple[Pile | None, int | None]:
        for pile in [*self.game.tableau, self.game.waste, *self.game.foundations, self.game.stock]:
            if pile.kind == PileKind.TABLEAU:
                for index in range(len(pile.cards) - 1, -1, -1):
                    if self._tableau_card_hit_rect(pile, index, layout).collidepoint(pos):
                        return pile, index
                if self._pile_rect(pile, layout).collidepoint(pos):
                    return pile, None
            elif self._pile_rect(pile, layout).collidepoint(pos):
                return pile, len(pile.cards) - 1 if pile.cards else None
        return None, None

    def _destination_at(self, pos: pygame.Vector2, layout: Layout) -> Pile | None:
        for pile in [*self.game.foundations, *self.game.tableau]:
            rect = self._pile_rect(pile, layout)
            if pile.kind == PileKind.TABLEAU:
                height = self._tableau_column_height(pile, layout)
                rect = pygame.Rect(rect.x, rect.y, rect.w, height)
            if rect.collidepoint(pos):
                return pile
        return None

    def _tableau_card_hit_rect(self, pile: Pile, card_index: int, layout: Layout) -> pygame.Rect:
        rect = self._card_rect(pile, card_index, layout)
        if card_index < len(pile.cards) - 1:
            offsets = self._tableau_offsets(pile, layout)
            exposed_height = max(1, offsets[card_index + 1] - offsets[card_index])
            rect.height = exposed_height
        return rect

    def _drag_height(self, cards: list[Card], layout: Layout) -> int:
        return sum(self._drag_gaps(cards, layout)) + layout.card_h

    def _clamp_drag_position(self, pos: pygame.Vector2, cards: list[Card], layout: Layout) -> pygame.Vector2:
        bottom_limit = layout.height - layout.bottom_margin
        max_y = max(layout.top_y, bottom_limit - self._drag_height(cards, layout))
        return pygame.Vector2(pos.x, min(max_y, max(layout.top_y, pos.y)))

    def _is_hint_card(self, pile: Pile, index: int) -> bool:
        return bool(
            self.hint
            and self.hint_timer > 0
            and self.hint.source == (pile.kind, pile.index)
            and index >= self.hint.card_index
        )

    def _toggle_pause(self) -> None:
        if self.state == AppState.PLAYING:
            self._autosave()
            self.state = AppState.PAUSED
        elif self.state == AppState.PAUSED:
            self.state = AppState.PLAYING

    def _toggle_fullscreen(self) -> None:
        self.settings.fullscreen = not self.settings.fullscreen
        flags = pygame.FULLSCREEN if self.settings.fullscreen else pygame.RESIZABLE
        self.screen = pygame.display.set_mode((self.settings.window_width, self.settings.window_height), flags)
        self.settings.save()

    def _new_game(self) -> None:
        self.game = SolitaireGame(random.randrange(1_000_000_000))
        self.statistics.record_game_started()
        self.statistics.save()
        self.win_recorded = False
        self.state = AppState.PLAYING
        self._clear_transient_card_state()
        self._autosave()

    def _clear_transient_card_state(self) -> None:
        self.drag = None
        self.animations.clear()
        self.hidden_until_animation.clear()
        self.hint = None
        self.hint_timer = 0.0
        self.auto_complete = False
        self.last_click_time = 0
        self.last_click_pile = None

    def _continue_game(self) -> None:
        loaded = load_game()
        if loaded is None:
            return
        self.game = loaded
        self.win_recorded = self.game.is_won()
        self.state = AppState.PLAYING
        self._clear_transient_card_state()

    def _handle_button_click(self, pos: pygame.Vector2) -> None:
        for button in self.buttons:
            if button.enabled and button.rect.collidepoint(pos):
                self._run_action(button.action)
                return

    def _run_action(self, action: str) -> None:
        if action == "new_game":
            self._new_game()
        elif action == "continue":
            self._continue_game()
        elif action == "statistics":
            self.state = AppState.STATS
        elif action == "settings":
            self.state = AppState.SETTINGS
        elif action == "help":
            self.state = AppState.HELP
        elif action == "exit":
            self.running = False
        elif action == "resume":
            self.state = AppState.PLAYING
        elif action == "menu":
            self._autosave()
            self.state = AppState.MENU
        elif action == "back":
            self.state = AppState.MENU
        elif action == "music_down":
            self.settings.music_volume -= 0.1
            self._settings_changed()
        elif action == "music_up":
            self.settings.music_volume += 0.1
            self._settings_changed()
        elif action == "sound_down":
            self.settings.sound_volume -= 0.1
            self._settings_changed()
        elif action == "sound_up":
            self.settings.sound_volume += 0.1
            self._settings_changed()
        elif action == "toggle_fullscreen":
            self._toggle_fullscreen()
        elif action == "card_back":
            self._cycle_setting("card_back", ["blue", "red", "emerald"])
        elif action == "background":
            self._cycle_setting("background", ["green_felt", "midnight", "royal"])
        elif action == "animation_speed":
            speeds = [0.5, 1.0, 1.5, 2.0]
            current = min(range(len(speeds)), key=lambda index: abs(speeds[index] - self.settings.animation_speed))
            self.settings.animation_speed = speeds[(current + 1) % len(speeds)]
            self._settings_changed()
        elif action == "draw_mode":
            self.settings.draw_count = 3 if self.settings.draw_count == 1 else 1
            self._settings_changed()

    def _cycle_setting(self, attr: str, values: list[str]) -> None:
        current = getattr(self.settings, attr)
        index = values.index(current) if current in values else 0
        setattr(self.settings, attr, values[(index + 1) % len(values)])
        self._settings_changed()

    def _settings_changed(self) -> None:
        self.settings.clamp()
        self.sound.set_volume()
        self.settings.save()

    def _remember_window_size(self) -> None:
        if not self.settings.fullscreen:
            width, height = self.screen.get_size()
            self.settings.window_width = width
            self.settings.window_height = height

    def _autosave(self) -> None:
        if self.state in {AppState.PLAYING, AppState.PAUSED} and not self.game.is_won():
            save_game(self.game)

    def _format_seconds(self, seconds: int) -> str:
        return f"{seconds // 60:02}:{seconds % 60:02}"

    def _animation_duration(self, base: float) -> float:
        return base / self.settings.animation_speed
