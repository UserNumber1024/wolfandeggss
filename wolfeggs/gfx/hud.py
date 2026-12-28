"""HUD и баннеры волн/этапов."""

from __future__ import annotations

import math

import pygame

from .. import balance as B
from ..logic.game import Game
from . import texts
from .effects_colors import COMBO_COLORS
from .font import PixelFont
from .layout import HUD_H, W
from .sprites import Sprites
from .trim import panel
from .atlas import kit

TEXT = (255, 240, 200)
SHADOW = (20, 16, 28)
HEARTS_X = 212


def hud_wave_label(game: Game) -> str:
    if game.boss:
        return f"БОСС   {game.hp}/{B.BOSS_HITS}"
    n = game.params.number + game.cycle * B.TOTAL_WAVES
    if game.classic:
        return f"КЛАССИКА   {n}"
    return texts.HUD_WAVE.format(s=game.params.stage, n=n)


def draw_hud(surf: pygame.Surface, game: Game, font: PixelFont, sprites: Sprites, heart_flash: float,
             t: float = 0.0) -> None:
    if game.classic:
        surf.fill((38, 51, 41), (0, 0, W, HUD_H))
    else:
        surf.blit(panel(W+24, HUD_H+8), (-12, -8))
        surf.blit(kit()[9], (14, 5))
    big = font
    surf.blit(big.render(texts.SCORE.format(score=game.score), TEXT, SHADOW),
              (16 if game.classic else 48, 4))

    # сердца
    slots = max(2 if game.hardcore else 6 if game.classic else B.LIVES_START_HALVES, game.lives.halves + game.lives.halves % 2) // 2
    x0 = HEARTS_X
    blink = heart_flash > 0 and math.sin(heart_flash * 40) > 0
    for i in range(slots):
        h = game.lives.halves - i * 2
        key = "full" if h >= 2 else ("half" if h == 1 else "empty")
        if blink and key != "full" and h >= -1:
            continue
        heart = sprites.hearts_x2[key]
        if i == 0 and h <= 2 and math.sin(t*9) > .5:
            heart = pygame.transform.scale(heart, (38, 34))
        surf.blit(heart, heart.get_rect(center=(x0 + i*38 + 17, 18)))

    ws = big.render(hud_wave_label(game), TEXT, SHADOW)
    surf.blit(ws, (W // 2 - ws.get_width() // 2 + 64, 2))

    mult = game.combo.multiplier
    if mult > 1 and not game.classic:
        pulse = 2 if math.sin(t * 10) > 0.6 else 0
        cs = big.render(texts.COMBO.format(n=mult), COMBO_COLORS[mult], SHADOW)
        surf.blit(cs, (W - cs.get_width() - 16, 6 - pulse))


class Banner:
    IN, HOLD, OUT = 0.25, 0.7, 0.25

    def __init__(self) -> None:
        self.title: str | None = None
        self.subtitle: str | None = None
        self.t = 0.0
        self.queue: list[tuple[str, str | None]] = []

    @property
    def total(self) -> float:
        return self.IN + self.HOLD + self.OUT

    def show(self, title: str, subtitle: str | None = None) -> None:
        self.title, self.subtitle, self.t = title, subtitle, 0.0

    def update(self, dt: float) -> None:
        if self.title is None:
            return
        self.t += dt
        if self.t >= self.total:
            self.title = None

    Y = 220

    def rect(self, title_font: PixelFont, sub_font: PixelFont) -> pygame.Rect:
        """Лента по ширине текста, по центру — не закрывает курятники по краям."""
        tw, th = title_font.size(self.title or "")
        sw = sub_font.size(self.subtitle)[0] if self.subtitle else 0
        h = th + 32 + (sub_font.size("A")[1] + 12 if self.subtitle else 0)
        w = max(tw, sw) + 96
        return pygame.Rect(W // 2 - w // 2, self.Y, w, h)

    def draw(self, surf: pygame.Surface, title_font: PixelFont, sub_font: PixelFont) -> None:
        if self.title is None:
            return
        t = self.t
        if t < self.IN:
            k = 1 - (1 - t / self.IN) ** 3
            dx = int((1 - k) * -W)
        elif t < self.IN + self.HOLD:
            dx = 0
        else:
            k = (t - self.IN - self.HOLD) / self.OUT
            dx = int(k * k * W)
        ts = title_font.render(self.title, (255, 236, 150), SHADOW)
        r = self.rect(title_font, sub_font)
        y = r.y
        surf.blit(panel(*r.size, True), (r.x + dx, y))
        surf.blit(ts, (W // 2 - ts.get_width() // 2 + dx, y + 16))
        if self.subtitle:
            ss = sub_font.render(self.subtitle, (150, 220, 255), SHADOW)
            surf.blit(ss, (W // 2 - ss.get_width() // 2 + dx, y + 28 + ts.get_height()))
