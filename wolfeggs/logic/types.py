"""Базовые типы игровой логики."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Side(Enum):
    LEFT = -1
    RIGHT = 1


@dataclass(frozen=True)
class Pos:
    """Позиция волка или жёлоба: сторона и ярус (0 — верхний, 3 — нижний)."""

    side: Side
    row: int


class Dir(Enum):
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"


class EggKind(Enum):
    NORMAL = "normal"
    GOLDEN = "golden"
    ROTTEN = "rotten"
    HEART = "heart"
    CLOCK = "clock"
    MAGNET = "magnet"
    SILENCE = "silence"


    TWIN = "twin"
    STEEL = "steel"
    MIRROR = "mirror"
    NET = "net"
    FEATHER = "feather"
    GILT = "gilt"
    COSTUME = "costume"
    CHICK = "chick"
    SPLIT = "split"
    BOMB = "bomb"
    ICE = "ice"
    RETURN = "return"
    GHOST = "ghost"
    CROW = "crow"
    FROST = "frost"


K = EggKind
DANGER = frozenset({K.ROTTEN, K.BOMB})
MANDATORY = frozenset({K.NORMAL, K.GOLDEN, K.CHICK, K.SPLIT, K.ICE, K.RETURN, K.GHOST, K.CROW, K.FROST})
BONUS = frozenset(K) - MANDATORY - DANGER

MODES = ("adventure", "classic", "endless", "hardcore")


class SpecialWave(Enum):
    GOLD_RUSH = "gold_rush"


@dataclass
class Egg:
    id: int
    chute: Pos
    kind: EggKind
    lay_time: float  # мировое время, когда яйцо начинает катиться
    roll_time: float
    origin: Pos | None = None
    split_at: float | None = None
    feather: float = 0.0

    @property
    def edge_time(self) -> float:
        return self.lay_time + self.roll_time

    @property
    def arrival(self) -> float:
        return self.edge_time + self.feather

    def progress(self, now: float) -> float:
        if now <= self.lay_time:
            return 0.0
        return min(1.0, (now - self.lay_time) / self.roll_time)
