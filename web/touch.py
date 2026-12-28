"""Touch controls for the browser build. Coordinates are in game pixels."""
import json

import pygame as pg

from wolfeggs import balance as B
from wolfeggs.gfx import texts
from wolfeggs.gfx.finale import DURATION
from wolfeggs.gfx.layout import W, ROW_Y, CHUTE_START_X, CHUTE_END_X, CHUTE_DROP
from wolfeggs.gfx.trim import panel
from wolfeggs.logic.types import Side, Pos, MODES
from wolfeggs.screens.play import PlayScreen
from wolfeggs.screens.settings import SettingsScreen
from wolfeggs.screens.title import TitleScreen


def target(x, y, rows):
    distance = min(x, W-x)
    progress = (distance-CHUTE_START_X)/(CHUTE_END_X-CHUTE_START_X)
    level = y + CHUTE_DROP * (1-max(0, min(progress, 1)))
    row = min(rows, key=lambda r: abs(ROW_Y[r]-level))
    return Pos(Side.LEFT if x < W//2 else Side.RIGHT, row)


def press(screen, key):
    screen.handle(pg.event.Event(pg.KEYDOWN, key=key, mod=0, unicode=""))


class Controls:
    def __init__(self, app, window):
        self.app = app
        self.window = window
        self.dest = None
        self.previous = None
        self.buttons = []
        self.active = False

    def poll(self):
        screen = self.app.screen
        data = str(self.window.wolfTaps())
        self.active = data.startswith("T")
        if isinstance(screen, PlayScreen):
            screen.renderer.touch = self.active
        if not self.active:
            self.dest = None
        for x, y in json.loads(data[1:]) if len(data) > 1 else ():
            if x < 0:
                if isinstance(screen, PlayScreen):
                    screen._set_paused(True)
                break
            action = next((a for rect, a in self.buttons if rect.collidepoint(x, y)), None)
            if action is not None:
                self.dest = None
                if isinstance(action, tuple):
                    screen.selected, key = action
                    press(screen, key)
                else:
                    press(screen, action)
                break
            if isinstance(screen, PlayScreen) and not screen.paused and not screen.finished:
                self.dest = target(x, y, screen.game.open_rows)
                screen.renderer.highlight(self.dest)
        if (screen is not self.app.screen or not isinstance(screen, PlayScreen)
                or screen.finished or screen.paused):
            self.dest = None
        if not self.dest:
            return
        pos = screen.game.wolf
        if pos == self.dest or self.dest.row not in screen.game.open_rows:
            self.dest = None
        elif screen.renderer.move_t >= 1:
            # One normal move at a time. A new tap can change the destination.
            if pos.side != self.dest.side:
                press(screen, pg.K_LEFT if self.dest.side == Side.LEFT else pg.K_RIGHT)
            else:
                press(screen, pg.K_UP if self.dest.row < pos.row else pg.K_DOWN)

    def label(self, text, x, y, gold=False, small=False):
        font = self.app.font if small else self.app.font2
        color = (255, 216, 105) if gold else (235, 246, 255)
        image = font.render(text, color, (21, 14, 33))
        self.app.canvas.blit(image, image.get_rect(center=(x,y)))

    def button(self, text, x, y, w, action, gold=False):
        rect = pg.Rect(0, 0, w, 80)
        rect.center = x, y
        self.app.canvas.blit(panel(w, 80), rect)
        self.label(text, x, y, gold)
        if action is not None:
            self.buttons.append((rect.inflate(0, 8), action))

    def chooser(self, text, y, index):
        self.button("-", 376, y, 112, (index, pg.K_LEFT), True)
        self.label(text, 640, y)
        self.button("+", 904, y, 112, (index, pg.K_RIGHT), True)

    def draw(self):
        screen = self.app.screen
        surf = self.app.canvas
        self.buttons.clear()
        if not self.active:
            if self.previous is not None:
                self.previous = None
                self.window.wolfMenu = False
            return
        if self.previous is not screen:
            self.previous = screen
            self.dest = None
            self.window.wolfMenu = isinstance(screen, SettingsScreen)
        if isinstance(screen, TitleScreen):
            surf.blit(panel(770, 450, True), (255, 208))
            self.chooser(texts.MODE_NAMES[screen.mode], 280, 0)
            self.chooser(B.SUITS[self.app.save.suit], 370, 2)
            self.button("ИГРАТЬ", 480, 466, 308, (0, pg.K_RETURN), True)
            self.button("НАСТРОЙКИ", 800, 466, 308, (1, pg.K_RETURN))
            score = getattr(self.app.save, MODES[screen.mode] if screen.mode else "best_score")
            self.label(texts.BEST.format(score=score), 640, 546, True, True)
            self.label("КАСАЙСЯ ЖЕЛОБА   /   ПАУЗА ВВЕРХУ", 640, 596, small=True)
        elif isinstance(screen, SettingsScreen):
            surf.blit(panel(800, 414), (240, 182))
            for i, name in enumerate(screen._labels()[:2]):
                self.chooser(name, 236 + i*90, i)
            if self.window.document.fullscreenEnabled:
                self.button("ПОЛНЫЙ ЭКРАН", 640, 416, 640, None)
            self.button("НАЗАД", 640, 518, 640, pg.K_ESCAPE, True)
        elif isinstance(screen, PlayScreen):
            if screen.paused or screen.finished:
                if screen.finale and screen.finale.time < DURATION:
                    return
                y = 638 if screen.paused else 506
                surf.blit(panel(782, 106), (249, y-53))
                self.button("ПРОДОЛЖИТЬ" if screen.paused else "ЗАНОВО",
                            458, y, 352, pg.K_SPACE if screen.paused else pg.K_r, True)
                self.button("В МЕНЮ", 822, y, 352, pg.K_ESCAPE)
            else:
                self.buttons.append((pg.Rect(0, 0, W, 76), pg.K_SPACE))
                surf.blit(panel(76, 52), (1192, 0))
                for x in (1218, 1234):
                    pg.draw.rect(surf, (255, 219, 112), (x, 13, 9, 26))
