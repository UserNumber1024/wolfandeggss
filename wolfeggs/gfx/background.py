"""Сезонные фоны с параллаксом, освещением и анимированным декором."""

from __future__ import annotations

import math
import sys
import random
from typing import Sequence

import pygame

from ..logic.types import Side
from . import scenery as sc
from .layout import H, W
from .atlas import landscape, clouds
from .palettes import STAGE_PALETTES
from .sprites import Sprites

CROSSFADE = 2.0
REVEAL_TIME = 1.2
CHIMNEYS = {1: [(190, 233), (469, 239)], 2: [(195, 236)],
            3: [(190, 244)], 4: [(194, 250), (465, 250)]}
SUN = {1: (121, 57), 2: (141, 54), 3: (376, 124), 4: (444, 44)}


class StageScene:
    """Фон без игровых объектов. Погода и движение не зависят от логики яиц."""

    def __init__(self, sprites: Sprites, stage: int):
        self.sprites, self.stage = sprites, stage
        self.t = 0.
        self.pal = STAGE_PALETTES[stage]
        self.plate = landscape(stage, (W + 8, H))
        self.dusk = 0.0
        self._dusk_plates = [self.plate]
        self._touch_plate = None
        self._dusk_y = 0
        self.critters = []
        self._spawn_timer = .5
        self.clouds = []
        tint = ((255, 255, 255), (255, 244, 208), (255, 159, 125), (90, 119, 212))[stage - 1]
        for x, y, variant, speed in [(56, 83, 2, 4), (158, 33, 0, 3), (236, 73, 1, 4),
                                      (351, 35, 2, 4), (433, 45, 3, 3), (532, 88, 1, 4)]:
            cloud = clouds()[variant].copy()
            cloud.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
            cloud.set_alpha((233, 239, 150, 103)[stage-1])
            self.clouds.append([float(2*x), 2*y, 2*speed, cloud])
        self.smoke = pygame.Surface((62, 96), pygame.SRCALPHA)
        self.halo = pygame.Surface((240, 240), pygame.SRCALPHA)
        for r in range(118, 0, -2):
            pygame.draw.circle(self.halo, (255, 215, 136, int(66 * (1-r/120)**2)), (120, 120), r)
        self.light = pygame.Surface((W, H))
        self.light.fill(((255, 230, 160), (255, 244, 146), (106, 52, 94), (55, 81, 175))[stage - 1])

    def update(self, dt: float, wind: float) -> None:
        self.t += dt
        for c in self.clouds:
            c[0] += c[2] * (1 + 4 * wind) * dt
            if c[0] > W + 60:
                c[0] = -c[3].get_width() - 10
        self._spawn_timer -= dt
        if self._spawn_timer <= 0:
            self._spawn_timer = random.uniform(3, 7)
            self._spawn_critter()
        for cr in self.critters:
            cr["x"] += cr["vx"] * dt
            cr["y"] += math.sin(self.t * cr["wob"]) * cr["amp"] * dt
        self.critters = [cr for cr in self.critters if -20 < cr["x"] < W + 20]

    def _spawn_critter(self) -> None:
        kind = {1: "bird", 2: "butterfly", 3: "crow", 4: None}[self.stage]
        if kind is None or len(self.critters) > 5:
            return
        left = random.random() < 0.5
        y = random.uniform(80, 280) if kind != "butterfly" else random.uniform(400, 600)
        speed = {"bird": 80, "butterfly": 36, "crow": 60}[kind]
        self.critters.append({"kind": kind, "x": -10 if left else W + 10, "y": y,
                              "vx": speed if left else -speed, "wob": random.uniform(2, 5),
                              "amp": 20 if kind == "butterfly" else 8})

    def prepare_dusk(self):
        """Подготовить одну полосу фона за кадр, без скачка при первой ловле."""
        if len(self._dusk_plates) == 6:
            return
        level = len(self._dusk_plates)
        if self._dusk_y == 0:
            self._next_plate = self.plate.copy()
        strip = (0, self._dusk_y, self.plate.get_width(), 60)
        self._next_plate.fill((8*level, 6*level, 2*level), strip, pygame.BLEND_RGB_SUB)
        self._dusk_y += 60
        if self._dusk_y >= H:
            self._dusk_plates.append(self._next_plate)
            self._dusk_y = 0

    def draw_back(self, surf: pygame.Surface, par: float, wind: float, touch=False) -> None:
        shift = -round(par * 4)
        level = min(round(self.dusk * 5), len(self._dusk_plates) - 1)
        plate = self._dusk_plates[level]
        if touch and not level:
            if self._touch_plate is None:
                self._touch_plate = self.plate.copy()
                self._touch_plate.fill((238, 238, 238), special_flags=pygame.BLEND_RGB_MULT)
            plate = self._touch_plate
        surf.blit(plate, (shift - 4, 0))
        sun_x, sun_y = SUN[self.stage]
        self.halo.set_alpha(165 + round(85 * math.sin(self.t * .88)))
        surf.blit(self.halo, (2*sun_x + shift - 120, 2*sun_y - 120))
        for x, y, _, cloud in self.clouds:
            surf.blit(cloud, (round(x - par * 6), y))
        for x, y in CHIMNEYS[self.stage]:
            self.smoke.fill((0, 0, 0, 0))
            for i in range(12):
                f = (self.t * .32 + i/12) % 1
                dx = int(10 + (18 + 16 * wind) * f + 4 * math.sin(self.t * 2 - f * 9))
                pygame.draw.circle(self.smoke, (255, 239, 218, int((1-f)*145)),
                                   (dx, 88 - int(f*80)), int(4 + f*10))
            surf.blit(self.smoke, (2*x + shift - 10, 2*y - 90))
        if self.stage == 2:
            self._draw_windmill(surf, 922 + shift, 490)
        if self.stage == 4:
            for i, x in enumerate((35, 44, 52, 61, 110, 124, 132, 206, 214, 223, 232,
                                   373, 383, 403, 444, 455, 508, 527, 542, 585, 591)):
                if math.sin(i*7+self.t*2) > .3:
                    pygame.draw.circle(surf, (255, 248, 175), (2*x+shift, 636+int(4*math.cos(x))), 2)
        for cr in self.critters:
            frames = getattr(self.sprites, cr["kind"])
            img = frames[int(self.t * 6) % len(frames)]
            if cr["vx"] < 0:
                img = pygame.transform.flip(img, True, False)
            surf.blit(img, (int(cr["x"]), int(cr["y"])))
        # В WebAssembly избегаем полноэкранного смешивания почти прозрачного слоя.
        if sys.platform != "emscripten":
            self.light.set_alpha(round(5 + 5 * math.sin(self.t * .48)))
            surf.blit(self.light, (0, 0))

    def draw_front(self, surf, par):
        if self.stage == 4:
            return
        colors = ((87, 147, 33), (144, 186, 36), (203, 121, 38))
        for i in range(46):
            x = (i * 197 % W) - round(par * 8)
            y = H - i * 14 % 28
            lean = round(6 * math.sin(self.t * 2.7 + x * .04))
            pygame.draw.line(surf, colors[self.stage-1], (x, y), (x+lean, y-8-2*(i%5)), 4)

    def _draw_windmill(self, surf, x, y):
        a = self.t * .72
        sail, sail_dark, spar = (236, 226, 200), (190, 176, 150), self.pal["wood_dark"]
        for k in range(4):
            ang = a + k * math.pi / 2
            ca, sa = math.cos(ang), math.sin(ang)
            ex, ey = x + ca * 64, y + sa * 64
            px, py = -sa * 12, ca * 12
            mx, my = x + ca * 20, y + sa * 20
            pygame.draw.polygon(surf, sail, [(mx, my), (ex, ey), (ex + px, ey + py), (mx + px, my + py)])
            pygame.draw.polygon(surf, sail_dark, [(mx + px * 0.5, my + py * 0.5), (ex + px * 0.5, ey + py * 0.5),
                                                  (ex + px, ey + py), (mx + px, my + py)])
            for f in (0.45, 0.7, 0.95):
                pygame.draw.line(surf, spar, (x + ca * 64 * f, y + sa * 64 * f),
                                 (x + ca * 64 * f + px, y + sa * 64 * f + py))
            pygame.draw.line(surf, spar, (x, y), (ex, ey), 4)
        pygame.draw.circle(surf, spar, (x, y), 6)


def prebuild_scenes(sprites: Sprites) -> None:
    """Построить сцены и декор всех сезонов заранее (смена этапа без подвисания)."""
    clouds()
    for stage in STAGE_PALETTES:
        landscape(stage, (W + 8, H))
        sc.rig_for(stage)


class BackgroundDirector:
    def __init__(self, sprites: Sprites, stage: int, open_rows: Sequence[int]):
        self.sprites = sprites
        self.stage = stage
        self.scene = StageScene(sprites, stage)
        self.old: StageScene | None = None
        self.fade = 0.0
        self.wind = 0.0
        self.par = 0.0
        self.row_reveal = {r: (1.0 if r in open_rows else 0.0) for r in range(4)}
        self._opening: set[int] = set()
        self._tmp = pygame.Surface((W, H))

    def set_stage(self, stage: int) -> None:
        if stage == self.stage:
            return
        self.old = self.scene
        self.scene = StageScene(self.sprites, stage)
        self.stage = stage
        self.fade = CROSSFADE

    def open_row(self, row: int) -> None:
        if self.row_reveal[row] < 1.0:
            self._opening.add(row)

    def set_wind(self, strength: float) -> None:
        self.wind = max(0.0, min(1.0, strength))

    def update(self, dt: float, wolf_side: Side) -> None:
        target = wolf_side.value
        self.par += (target - self.par) * min(1.0, dt / 0.3)
        self.scene.update(dt, self.wind)
        if self.old is not None:
            self.old.update(dt, self.wind)
            self.fade -= dt
            if self.fade <= 0:
                self.old = None
        for row in list(self._opening):
            self.row_reveal[row] = min(1.0, self.row_reveal[row] + dt / REVEAL_TIME)
            if self.row_reveal[row] >= 1.0:
                self._opening.discard(row)

    def draw_back(self, surf: pygame.Surface, touch=False) -> None:
        self.scene.draw_back(surf, self.par, self.wind, touch)
        if self.old is not None:
            self.old.draw_back(self._tmp, self.par, self.wind, touch)
            self._tmp.set_alpha(int(255 * max(0.0, self.fade / CROSSFADE)))
            surf.blit(self._tmp, (0, 0))

    def draw_front(self, surf: pygame.Surface) -> None:
        self.scene.draw_front(surf, self.par)

