"""Ступенчатая окантовка деревянных рам и эмалевых вставок."""
from functools import lru_cache

import pygame as pg

from .atlas import extras


@lru_cache(maxsize=32)
def panel(w, h, ornate=False):
    image = pg.Surface((w, h), pg.SRCALPHA)
    for inset, color in enumerate(("#211429", "#75331f", "#ffcb64", "#b8642c",
                                   "#4d2427", "#10172f", "#394e78", "#1a2949")):
        d = inset * 2 if ornate else inset
        r = image.get_rect().inflate(-2*d, -2*d)
        step = 4 if ornate else 2
        pg.draw.rect(image, color, r.inflate(-step*4, 0))
        pg.draw.rect(image, color, r.inflate(-step*2, -step*2))
        pg.draw.rect(image, color, r.inflate(0, -step*4))
    if ornate:
        leaf = extras()[11]
        for right in (False, True):
            for bottom in (False, True):
                image.blit(pg.transform.flip(leaf, right, bottom),
                           (w-49 if right else 3, h-43 if bottom else 3))
    return image


def divider(s, x, y, width):
    s.fill("#0f1831", (x, y, width, 4))
    s.fill("#52648a", (x, y+2, width, 2))
    for dx in (-6, -2, 2):
        height = 12 if dx == -2 else 6
        s.fill("#ffca65", (x+width//2+dx, y+2-height//2, 4, height))
