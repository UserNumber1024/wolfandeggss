"""Проверка справедливости набора яиц (spec 5.7).

Проверяем, можно ли собрать все безопасные яйца и избежать опасных.
Бонус можно пропустить без штрафа, но игрок должен иметь шанс его поймать.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .types import DANGER, EggKind, Pos
from .wolf import distance


@dataclass(frozen=True)
class Arrival:
    time: float
    pos: Pos
    kind: EggKind


def is_feasible(
    arrivals: Iterable[Arrival],
    start: frozenset[Pos],
    start_time: float,
    positions: frozenset[Pos],
    step_time: float,
) -> bool:
    events = sorted(arrivals, key=lambda a: (a.time, a.kind in DANGER))
    reach = set(start)
    t = start_time
    for a in events:
        k = int((a.time - t + 1e-9) // step_time)
        reach = {p for p in positions if any(distance(r, p) <= k for r in reach)}
        if a.kind in DANGER:
            reach.discard(a.pos)
        else:
            reach = {a.pos} if a.pos in reach else set()
        if not reach:
            return False
        t = a.time
    return True
