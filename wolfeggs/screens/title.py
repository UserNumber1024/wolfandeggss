"""Титульный экран с живым весенним фоном (spec 6)."""

from __future__ import annotations

import math

import pygame

from ..gfx import texts
from ..gfx.trim import panel, divider
from ..gfx.atlas import extras
from ..gfx.background import BackgroundDirector
from .. import balance as B
from ..logic.types import MODES
from ..gfx.arcade import dress
from ..gfx.layout import GROUND_Y, W
from ..gfx.weather import Weather
from ..logic.types import Side
from .base import CONFIRM_KEYS, DIR_KEYS, Screen, dim, draw_menu


class TitleScreen(Screen):
    def __init__(self, app):
        super().__init__(app)
        self.selected = 0
        self.mode = 0
        self.t = 0.0
        self.bg = BackgroundDirector(app.sprites, 1, (1, 2))
        self.weather = Weather(1)
        self.weather.set_intensity(0.3)

    def on_enter(self) -> None:
        m = self.app.music
        m.play_stage(0)
        m.set_flags(False, False, False)
        m.set_intensity(0.3)

    def handle(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        d = DIR_KEYS.get(event.key)
        if d in ("up", "down"):
            self.selected = (self.selected + (1 if d == "down" else -1)) % len(texts.MENU)
            self.app.sfx.play("menu_move")
        elif d in ("left", "right"):
            self.cycle(1 if d == "right" else -1)
        elif event.key in CONFIRM_KEYS:
            self.app.sfx.play("menu_select")
            self._select()
        elif event.key == pygame.K_ESCAPE:
            self.app.quit()

    def cycle(self, delta):
        if self.selected == 0:
            self.mode = (self.mode + delta) % len(MODES)
        elif self.selected == 2:
            save = self.app.save
            options = [i for i in range(len(B.SUITS)) if save.unlocked & (1 << i)]
            save.suit = options[(options.index(save.suit) + delta) % len(options)]
            self.app.store_save()
        self.app.sfx.play("menu_move")

    def _select(self) -> None:
        from .play import PlayScreen
        from .settings import SettingsScreen

        if self.selected == 0:
            self.app.switch(PlayScreen(self.app, mode=MODES[self.mode]))
        elif self.selected == 1:
            self.app.switch(SettingsScreen(self.app, back=self))
        elif self.selected == 2:
            self.cycle(1)
        else:
            self.app.quit()

    def update(self, dt: float) -> None:
        self.t += dt
        self.bg.update(dt, Side.LEFT if math.sin(self.t * 0.4) < 0 else Side.RIGHT)
        self.weather.update(dt)

    def draw(self, surf: pygame.Surface) -> None:
        app = self.app
        self.bg.draw_back(surf)
        wolf = app.sprites.wolf["idle"][1 if (self.t % 3.2) > 3.05 else 0]
        wolf = dress(wolf, app.save.suit, Side.RIGHT)
        self.bg.draw_front(surf)
        self.weather.draw(surf)
        dim(surf, 60)
        surf.blit(panel(750, 344, True), (265, 211))
        divider(surf, 345, 432, 590)
        surf.blit(extras()[7], (490, 438))
        wolf = pygame.transform.scale_by(wolf, 1.5)
        surf.blit(wolf, wolf.get_rect(midbottom=(136, GROUND_Y + round(3*math.sin(self.t*3)))))
        title = app.font5.render(texts.TITLE, (255, 220, 100), (60, 20, 30))
        bob = int(math.sin(self.t * 2) * 4)
        depth = app.font5.render(texts.TITLE, (162, 62, 33), (43, 19, 37))
        surf.blit(depth, (W // 2 - depth.get_width() // 2, 86 + bob))
        surf.blit(title, (W // 2 - title.get_width() // 2, 80 + bob))
        sub = app.font2.render(texts.SUBTITLE, (255, 255, 255), (20, 16, 28))
        surf.blit(sub, (W // 2 - sub.get_width() // 2, 176))
        items = list(texts.MENU)
        items[0] = texts.MODE_NAMES[self.mode]
        items[2] += "   " + B.SUITS[app.save.suit]
        draw_menu(surf, app.font2, items, self.selected, W // 2, 260, self.t)
        record = getattr(app.save, MODES[self.mode] if self.mode else "best_score")
        for y, line in [(450, texts.BEST.format(score=record)),
                        (488, "ВЛЕВО / ВПРАВО   РЕЖИМ И КОСТЮМ     ENTER   ВЫБРАТЬ"),
                        (516, texts.HINT_CONTROLS)]:
            label = app.font.render(line, (255, 235, 178), (20, 16, 28))
            surf.blit(label, (W // 2 - label.get_width() // 2, y))
