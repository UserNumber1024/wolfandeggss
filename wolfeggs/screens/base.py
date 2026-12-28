"""Базовый экран."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from ..gfx.atlas import kit
from ..gfx.trim import panel

if TYPE_CHECKING:
    from ..app import App

DIR_KEYS = {
    pygame.K_UP: "up", pygame.K_w: "up",
    pygame.K_DOWN: "down", pygame.K_s: "down",
    pygame.K_LEFT: "left", pygame.K_a: "left",
    pygame.K_RIGHT: "right", pygame.K_d: "right",
}
CONFIRM_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)


class Screen:
    def __init__(self, app: "App"):
        self.app = app

    def on_enter(self) -> None:
        pass

    def handle(self, event: pygame.event.Event) -> None:
        pass

    def update(self, dt: float) -> None:
        pass

    def draw(self, surf: pygame.Surface) -> None:
        pass


def draw_menu(surf: pygame.Surface, font, items: list[str], selected: int, cx: int, y: int, t: float,
              gap: int = 44) -> None:
    """Вертикальное меню: выбранный пункт подсвечен и помечен стрелками."""
    width = max(font.size(label)[0] for label in items) + 108
    for i, label in enumerate(items):
        active = i == selected
        color = (255, 226, 120) if active else (230, 230, 240)
        img = font.render(label, color, (20, 16, 28))
        cy = y + i * gap + img.get_height() // 2
        if active:
            frame = panel(width, gap)
            surf.blit(frame, frame.get_rect(center=(cx, cy)))
            for sign in (-1, 1):
                star = kit()[9]
                x = cx + sign*(width//2 - 28 + int(t*4)%2*3)
                surf.blit(star, star.get_rect(center=(x, cy)))
        surf.blit(img, img.get_rect(center=(cx, cy)))


def dim(surf: pygame.Surface, alpha: int = 140) -> None:
    shade = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    shade.fill((10, 8, 20, alpha))
    surf.blit(shade, (0, 0))
