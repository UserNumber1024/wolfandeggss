"""Сборка и кеш всех спрайтов персонажей (строятся один раз при запуске)."""

from __future__ import annotations

from functools import lru_cache

import pygame

from ..logic.types import EggKind, DANGER, BONUS
from .atlas import actors, bosses, extras, frames, kit
from .palettes import OUTLINE
from .pixel import flip_h, outline

ROTATION_STEPS = 16


def rim(kind):
    if kind in DANGER:
        return (255, 67, 74)
    if kind in (EggKind.GOLDEN, EggKind.COSTUME):
        return (255, 188, 30)
    return (50, 222, 130) if kind in BONUS else (61, 177, 255)


@lru_cache(maxsize=1)
def shells():
    result = {}
    for name, order in (
        ("loot", "normal golden heart clock magnet silence twin steel mirror net feather gilt"),
        ("tricks", "costume chick split bomb ice return ghost crow frost rotten"),
    ):
        tiles = frames(name, 4, [(28, 36)] * 12)
        result.update(zip(map(EggKind, order.split()), tiles))
    return result


def make_egg(kind):
    egg = shells()[kind]
    if kind is not EggKind.NORMAL:
        egg = outline(outline(egg, rim(kind)), rim(kind))
    return outline(outline(egg, OUTLINE), OUTLINE)


class Sprites:
    def __init__(self) -> None:
        self.wolf, self.hen, self.hare = actors()
        self.wolf_left = {k: [flip_h(s) for s in v] for k, v in self.wolf.items()}
        self.hen_left = {k: [flip_h(s) for s in v] for k, v in self.hen.items()}
        self.egg = {kind: make_egg(kind) for kind in EggKind}
        self._touch_eggs = {}
        self.chick = kit()[4:6]
        self.bird = extras()[:2]
        self.butterfly = extras()[2:4]
        self.crow = [pygame.transform.smoothscale_by(f, .55) for f in bosses()[7:9]]
        shards = kit()[7]
        self.shell = [kit()[6], shards, pygame.transform.smoothscale(shards, (64, 14))]
        full = kit()[8]
        empty = full.copy()
        empty.fill((52, 70, 112), special_flags=pygame.BLEND_RGB_MIN)
        empty.fill((16, 28, 55), special_flags=pygame.BLEND_RGB_ADD)
        half = empty.copy()
        half.blit(full, (0, 0), (0, 0, 17, 30))
        self.hearts_x2 = {"full": full, "half": half, "empty": empty}
        self.icons_x2 = {EggKind.CLOCK: extras()[6], EggKind.MAGNET: extras()[5]}
        self.hearts = {k: pygame.transform.smoothscale_by(v, .5) for k, v in self.hearts_x2.items()}
        self.icons = {k: pygame.transform.smoothscale_by(v, .5) for k, v in self.icons_x2.items()}
        self._rot: dict[tuple[EggKind, float], pygame.Surface] = {}
        self._touch_rot: dict[tuple[EggKind, float], pygame.Surface] = {}

    def play_egg(self, kind, touch=False):
        if not touch:
            return self.egg[kind]
        if kind not in self._touch_eggs:
            src = self.egg[kind]
            # The extra outline is part of the 18% increase. HUD icons stay small.
            size = tuple(round(n * 1.18) - 2 for n in src.get_size())
            self._touch_eggs[kind] = outline(pygame.transform.scale(src, size), OUTLINE)
        return self._touch_eggs[kind]

    def egg_rotated(self, kind: EggKind, angle_step: float, touch=False) -> pygame.Surface:
        key = (kind, angle_step % ROTATION_STEPS)
        cache = self._touch_rot if touch else self._rot
        surf = cache.get(key)
        if surf is None:
            surf = pygame.transform.rotate(self.play_egg(kind, touch), -key[1] * 360 / ROTATION_STEPS)
            cache[key] = surf
        return surf

