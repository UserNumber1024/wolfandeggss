"""Сезонные иллюстрации и кадры персонажей. Размеры в игровых пикселях."""
from functools import lru_cache
from pathlib import Path

import pygame as pg

ASSETS = Path(__file__).resolve().parents[2] / "assets"
SEASONS = ("spring", "summer", "autumn", "winter")


@lru_cache(maxsize=4)
def landscape(stage, size):
    image = pg.image.load(str(ASSETS / (SEASONS[stage - 1] + ".png"))).convert()
    return pg.transform.smoothscale(image, size)


def frames(name, columns, sizes):
    sheet = pg.image.load(str(ASSETS / (name + ".png"))).convert_alpha()
    w, h = sheet.get_width() // columns, sheet.get_height() // (len(sizes) // columns)
    result = []
    for i, size in enumerate(sizes):
        cell = sheet.subsurface(i % columns * w, i // columns * h, w, h)
        box = cell.get_bounding_rect(min_alpha=150)
        # Отсекаем мягкое свечение за пределами силуэта до уменьшения.
        tile = cell.subsurface(box).copy()
        alpha = pg.surfarray.pixels_alpha(tile)
        alpha[alpha < 110] = 0
        del alpha
        result.append(pg.transform.smoothscale(tile, size))
    return result


@lru_cache(maxsize=1)
def clouds():
    return frames("clouds", 2, [(172, 66), (118, 36), (124, 28), (184, 66)])


@lru_cache(maxsize=1)
def coops():
    return frames("coops", 2, [(144, 120)] * 4)


@lru_cache(maxsize=1)
def actors():
    normal, blink, jump, catch, sad, happy = frames("wolf", 3, [
        (166, 146), (166, 146), (178, 134), (162, 130), (162, 136), (164, 146)
    ])
    hen, cluck, sleep, hare, joy, run = frames("animals", 3, [
        (44, 48), (54, 52), (44, 32), (74, 92), (78, 92), (98, 74)
    ])
    return ({"idle": [normal, blink], "move": [jump], "catch": [catch, happy], "sad": [sad]},
            {"idle": [hen, sleep], "cluck": [cluck, hen]}, [hare, joy, run])


@lru_cache(maxsize=1)
def kit():
    return frames("kit", 4, [
        (64, 54), (64, 54), (62, 54), (108, 38),
        (30, 30), (30, 30), (32, 24), (54, 22),
        (34, 30), (26, 26), (20, 20), (74, 64),
    ])


@lru_cache(maxsize=1)
def extras():
    return frames("extras", 4, [
        (36, 32), (36, 28), (32, 26), (22, 26),
        (42, 32), (32, 32), (30, 36), (40, 40),
        (52, 50), (16, 22), (22, 24), (46, 40),
    ])


@lru_cache(maxsize=1)
def hats():
    return frames("hats", 3, [
        (82, 50), (76, 44), (84, 58), (78, 55), (78, 52),
        (60, 68), (74, 54), (64, 54), (68, 52),
    ])


@lru_cache(maxsize=1)
def bosses():
    return frames("bosses", 3, [
        (60, 66), (80, 56), (64, 70), (52, 68), (80, 58), (56, 70),
        (62, 54), (76, 66), (76, 42), (64, 66), (80, 62), (68, 70),
    ])


@lru_cache(maxsize=1)
def beams():
    from .layout import CHUTE_END_X, CHUTE_START_X, CHUTE_DROP, GROUND_Y, ROW_Y
    width = CHUTE_END_X - CHUTE_START_X + 1
    rail, post, platform, snow = frames("rig", 1, [
        (width, 22), (GROUND_Y - ROW_Y[0], 34), (132, 28), (132, 34),
    ])
    # Верхняя кромка в каждом столбце следует линии движения яйца.
    chute = pg.Surface((width, rail.get_height()+CHUTE_DROP), pg.SRCALPHA)
    for x in range(width):
        y = round(CHUTE_DROP * x / (width-1))
        chute.blit(rail, (x, y), (x, 0, 1, rail.get_height()))
    return chute, pg.transform.rotate(post, 90), platform, snow
