"""Планировщик спавна яиц с гарантией справедливости (spec 5.5, 5.7)."""

from __future__ import annotations

import random
from dataclasses import replace
from typing import Collection, Sequence

from .. import balance as B
from .fairness import Arrival, is_feasible
from .types import DANGER, MANDATORY, Egg, EggKind, Pos, SpecialWave
from .waves import WaveParams, interval_at
from .wolf import distance


class Spawner:
    def __init__(self, rng: random.Random):
        self.rng = rng
        self.params: WaveParams | None = None
        self.wave_start = 0.0
        self.next_spawn = 0.0
        self._next_id = 1
        self.boss = 0
        self.rage = False
        self.feather = False
        self.hardcore = False
        self.volley = 0

    def start_wave(self, params: WaveParams, now: float) -> None:
        self.volley = 0
        self.params = params
        self.wave_start = now
        self.next_spawn = now

    def spawning(self, now: float) -> bool:
        return self.params is not None and now - self.wave_start < self.params.duration

    def update(
        self,
        now: float,
        pending: Sequence[Egg],
        active: Collection[Pos],
        positions: frozenset[Pos],
        lives_full: bool,
    ) -> list[Egg]:
        if not self.spawning(now) or now < self.next_spawn or not active:
            return []
        p = self.params
        kind = self._pick_kind(len(active), lives_full or self.hardcore)
        if self.boss:
            pattern = {
                1: (EggKind.NORMAL,),
                2: (EggKind.RETURN, EggKind.NORMAL, EggKind.RETURN),
                3: (EggKind.CROW, EggKind.NORMAL, EggKind.CROW, EggKind.BOMB),
                4: (EggKind.FROST, EggKind.FROST, EggKind.ICE,
                    EggKind.RETURN if self.rage else EggKind.NORMAL),
            }[self.boss]
            kind = pattern[self.volley % len(pattern)]
        # сортировка: порядок множества зависит от PYTHONHASHSEED, а зерно должно воспроизводить партию
        chutes = sorted(active, key=lambda q: (q.side.value, q.row))
        self.rng.shuffle(chutes)
        for chute in chutes[: B.SPAWN_ATTEMPTS]:
            cand = Egg(self._next_id, chute, kind, now + B.TELEGRAPH_TIME, p.roll_time)
            if kind in (EggKind.CHICK, EggKind.RETURN, EggKind.CROW) or (
                self.boss == 3 and kind is EggKind.BOMB
            ):
                origins = [q for q in chutes if q != chute and (kind is not EggKind.CHICK or
                           (q.side == chute.side and abs(q.row - chute.row) == 1))]
                if not origins:
                    continue
                cand.origin = origins[0]
                cand.roll_time *= B.DETOUR_SCALE
            if kind is EggKind.FROST:
                # Два яйца застывают одновременно, затем сходят с интервалом.
                cand.roll_time = 3.2 if self.volley % 4 == 0 else 2.85
            if self.feather and kind in MANDATORY:
                cand.feather = B.FEATHER_FALL
            batch = [cand]
            if kind is EggKind.SPLIT:
                batch.append(replace(cand, id=cand.id + 1, roll_time=cand.roll_time + B.SPLIT_GAP,
                                     split_at=cand.lay_time + B.SPLIT_POINT * cand.roll_time))
            if self.boss == 1 or (self.boss == 4 and self.rage and kind is EggKind.ICE):
                for i in range(1, 3 if self.rage else 2):
                    batch.append(replace(cand, id=cand.id + i, lay_time=cand.lay_time + i * B.VOLLEY_GAP))
            if all(self._acceptable(e, [*pending, *batch[:i]], positions, now)
                   for i, e in enumerate(batch)):
                self._next_id += len(batch)
                self.volley += 1
                jitter = self.rng.uniform(*B.SPAWN_JITTER)
                interval = interval_at(p, now - self.wave_start) * jitter
                if self.boss:
                    interval = B.BOSS_INTERVAL[int(self.rage)] * len(batch)
                    if kind is EggKind.FROST and self.volley % 4 == 1:
                        interval = .99
                self.next_spawn = now + interval
                return batch
        self.next_spawn = now + B.SPAWN_RETRY_DELAY
        return []

    def _pick_kind(self, active_count: int, lives_full: bool) -> EggKind:
        p = self.params
        if self.rng.random() >= p.special_chance:
            return EggKind.NORMAL
        if p.special is SpecialWave.GOLD_RUSH and self.rng.random() < B.GOLD_RUSH_GOLDEN_SHARE:
            return EggKind.GOLDEN
        weights = dict(B.SPECIAL_WEIGHTS)
        if not p.rotten_allowed:
            weights.pop("rotten")
            weights.pop("bomb")
        if lives_full:
            weights.pop("heart")
        if active_count <= B.SILENCE_MIN_ACTIVE:
            weights.pop("silence")
        names = list(weights)
        return EggKind(self.rng.choices(names, [weights[n] for n in names])[0])

    def _acceptable(
        self, cand: Egg, pending: Sequence[Egg], positions: frozenset[Pos], now: float
    ) -> bool:
        p = self.params
        for e in pending:
            if e.chute == cand.chute:
                if cand.split_at is None and abs(e.lay_time - cand.lay_time) < B.SAME_CHUTE_MIN_GAP:
                    return False
                # На одном жёлобе переход не нужен, в том числе при расщеплении.
                if (abs(e.arrival - cand.arrival) < B.SAME_CHUTE_ARRIVAL_GAP
                        or abs(e.edge_time - cand.edge_time) < B.SAME_CHUTE_ARRIVAL_GAP):
                    return False
                continue
            if e.kind in DANGER or cand.kind in DANGER:
                continue
            # Перо задерживает ловлю после края жёлоба. Оставляем время
            # от первой ловли до выхода следующего яйца, даже для бонусов.
            first, second = (e, cand) if e.edge_time <= cand.edge_time else (cand, e)
            steps = distance(first.chute, second.chute)
            gap = p.transition_gap(steps)
            if second.edge_time - first.arrival < gap - 1e-9:
                return False
        # Старт — все позиции: новое яйцо прибывает позже, чем волк
        # успевает дойти из любой точки (инвариант из test_balance).
        arrivals = [Arrival(e.arrival, e.chute, e.kind) for e in (*pending, cand)]
        return is_feasible(arrivals, positions, now, positions, B.HUMAN_STEP_TIME)
