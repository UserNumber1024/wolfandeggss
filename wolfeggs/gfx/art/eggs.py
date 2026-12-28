"""Яйца 14×18: обычное и спецяйца с метками."""

from __future__ import annotations

from ...logic.types import EggKind
from .canvas import Canvas

# цвета: 1 — основной, 2 — тень, 3 — блик
EGG_TONES = {
    EggKind.NORMAL: ((250, 244, 224), (214, 202, 176), (255, 255, 255)),
    EggKind.GOLDEN: ((255, 206, 60), (214, 150, 30), (255, 246, 180)),
    EggKind.ROTTEN: ((128, 164, 72), (88, 118, 48), (170, 200, 110)),
    EggKind.HEART: ((250, 170, 190), (214, 120, 150), (255, 226, 232)),
    EggKind.CLOCK: ((170, 214, 250), (110, 160, 214), (230, 244, 255)),
    EggKind.MAGNET: ((190, 196, 214), (140, 146, 170), (240, 240, 250)),
    EggKind.SILENCE: ((196, 176, 236), (150, 126, 200), (236, 226, 252)),
}


EW, EH = 14, 18

# Пиктограммы 7×7, по одному числу на строку.
MARKS = {
    "twin": (127, 34, 28, 0, 127, 34, 28),
    "steel": (8, 62, 62, 62, 28, 28, 8),
    "mirror": (8, 73, 107, 127, 107, 73, 8),
    "net": (85, 42, 85, 42, 85, 42, 85),
    "feather": (7, 15, 30, 60, 24, 32, 64),
    "gilt": (28, 42, 40, 28, 10, 42, 28),
    "costume": (99, 119, 127, 62, 62, 62, 62),
    "chick": (8, 28, 58, 31, 126, 62, 20),
    "split": (8, 8, 28, 42, 73, 73, 0),
    "bomb": (3, 12, 8, 62, 46, 62, 28),
    "ice": (8, 42, 28, 127, 28, 42, 8),
    "return": (16, 32, 126, 33, 17, 2, 60),
    "ghost": (28, 62, 42, 62, 62, 62, 42),
    "crow": (0, 65, 99, 119, 62, 28, 8),
    "frost": (127, 65, 73, 93, 73, 65, 127),
}


HEART_MARK = [".cc.cc.", "ccccccc", "ccccccc", ".ccccc.", "..ccc..", "...c..."]


def egg_grid(kind: EggKind) -> list[str]:
    c = Canvas(EW, EH)
    c.ellipse(7, 9.5, 6.7, 9.0, lambda x, y: "2" if (x >= 10 and y >= 7) or y >= 14 else "1")
    for x, y in ((3, 3), (3, 4), (4, 3), (3, 5), (4, 2)):
        c.put(x, y, "3")
    if kind is EggKind.ROTTEN:
        for x, y in ((7, 4), (4, 9), (8, 10), (3, 7), (6, 12), (9, 6)):
            c.put(x, y, "q")
    elif kind is EggKind.HEART:
        for dy, row in enumerate(HEART_MARK):
            for dx, ch in enumerate(row):
                if ch == "c":
                    c.put(2 + dx, 6 + dy, "c")
    elif kind is EggKind.CLOCK:
        c.ellipse(6, 8.5, 3.8, 3.8, "x")
        for x, y in ((6, 6), (6, 7), (6, 8), (7, 8), (8, 8)):
            c.put(x, y, "q")
    elif kind is EggKind.MAGNET:
        c.rect(3, 5, 2, 6, "c")
        c.rect(8, 5, 2, 6, "c")
        c.rect(3, 10, 7, 2, "c")
        c.rect(3, 5, 2, 1, "x")
        c.rect(8, 5, 2, 1, "x")
    elif kind is EggKind.SILENCE:
        c.rect(4, 6, 5, 1, "z")
        for x, y in ((7, 7), (6, 8), (5, 9)):
            c.put(x, y, "z")
        c.rect(4, 10, 5, 1, "z")
    elif kind is EggKind.GOLDEN:
        for x, y in ((8, 3), (9, 6), (7, 2)):
            c.put(x, y, "3")
    for y, bits in enumerate(MARKS.get(kind.value, ())):
        for x in range(7):
            if bits & (64 >> x):
                c.put(x + 4, y + 6, "q")
    return c.rows()


EGG_GRIDS = {kind: egg_grid(kind) for kind in EggKind}
