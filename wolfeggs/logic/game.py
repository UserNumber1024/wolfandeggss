"""Игровое состояние: волны, поимки, жизни, эффекты (spec 5)."""

from __future__ import annotations

import random
from dataclasses import replace
from .types import DANGER, MANDATORY, MODES
from .effects import DURATIONS
from enum import Enum

from .. import balance as B
from .effects import Effects
from .events import (
    CoopActivated, CoopSilenced, ComboReset, ComboUp, Defeat, EffectEnded, EffectStarted,
    EggCaught, EggLaid, EggMissed, EggTelegraphed, Event, HareHidden, HareShown,
    LifeChanged, RottenCaught, RottenDodged, RowOpened, StageStarted, Victory, WaveStarted,
    WolfMoved,
)
from .scoring import Combo, Lives
from .spawner import Spawner
from .types import BONUS, Dir, Egg, EggKind, Pos, Side
from .waves import stage_of, wave_params
from .wolf import all_positions, step

MAX_DT = 0.1


class Phase(Enum):
    BREAK = "break"
    WAVE = "wave"
    DRAIN = "drain"
    WON = "won"
    LOST = "lost"


def _pos_key(p: Pos) -> tuple[int, int]:
    return (p.side.value, p.row)


class Game:
    def __init__(
        self,
        rng: random.Random | None = None,
        start_wave: int = 1,
        invulnerable: bool = False,
        mode: str = "adventure",
    ):
        self.rng = rng or random.Random()
        self.invulnerable = invulnerable
        self.spawner = Spawner(self.rng)
        if mode not in MODES:
            raise ValueError(mode)
        self.mode = mode
        self.classic = mode == "classic"
        self.hardcore = mode == "hardcore"
        self.spawner.hardcore = self.hardcore
        self.boss = 0
        self.hp = 0
        self.clean = True
        self.suit = 0
        self.unlocked = 1
        self.twins: dict[Pos, float] = {}
        self.net = self.omelet = self.cycle = 0
        self.moved = -1.
        self.notice = ""
        self.notice_until = 0.
        self.wave_number = start_wave
        self.params = wave_params(start_wave, classic=self.classic)
        self.phase = Phase.BREAK
        self.world_time = 0.0
        self.real_time = 0.0
        self.wave_start = 0.0
        self.break_end = B.BREAK_DURATION
        self.eggs: list[Egg] = []
        self.combo = Combo()
        self.lives = Lives()
        if self.classic or self.hardcore:
            self.lives.halves = 6 if self.classic else 2
        self.effects = Effects()
        self.score = 0
        self.hare_visible = False
        self._hare_schedule: list[tuple[float, bool]] = []
        self.active_coops: set[Pos] = set()
        self.silenced: set[Pos] = set()
        self.max_wave_reached = 0
        self.wolf = Pos(Side.LEFT, 1)
        self._laid: set[int] = set()
        stage = stage_of(start_wave)
        # Перед первой волной этапа ярусы прошлого этапа: новые откроются анимацией.
        # Старт с середины этапа (отладка) сразу получает все ярусы этапа.
        first_of_stage = (start_wave - 1) % B.WAVES_PER_STAGE == 0
        self._open_rows = B.STAGE_OPEN_ROWS[max(1, stage - 1) if first_of_stage else stage]
        self._pending: list[Event] = self._prepare_break(start_wave)

    # --- состояние -----------------------------------------------------------
    @property
    def open_rows(self) -> tuple[int, ...]:
        return self._open_rows

    def positions(self) -> frozenset[Pos]:
        return all_positions(self._open_rows)

    @property
    def wave_progress(self) -> float:
        if self.boss:
            return 1 - self.hp / B.BOSS_HITS
        if self.phase is Phase.WAVE:
            return min(1.0, (self.world_time - self.wave_start) / self.params.duration)
        return 1.0 if self.phase is Phase.DRAIN else 0.0

    # --- ввод ----------------------------------------------------------------
    def move(self, d: Dir) -> list[Event]:
        if self.phase not in (Phase.BREAK, Phase.WAVE, Phase.DRAIN):
            return []
        new = step(self.wolf, d, self._open_rows)
        if new == self.wolf:
            return []
        old, self.wolf = self.wolf, new
        self.moved = self.real_time
        return [WolfMoved(old, new)]

    def skip_wave(self) -> list[Event]:
        """Только для отладки: снять яйца без штрафа и завершить волну."""
        if self.phase is Phase.BREAK:
            self.break_end = self.world_time
        elif self.phase in (Phase.WAVE, Phase.DRAIN):
            self.eggs.clear()
            self.hp = 0
            self.spawner.params = None
            self.phase = Phase.DRAIN
        return []

    # --- такт ----------------------------------------------------------------
    def update(self, dt: float) -> list[Event]:
        if self.phase in (Phase.WON, Phase.LOST):
            return []
        dt = min(dt, MAX_DT)
        ev, self._pending = self._pending, []
        self.real_time += dt
        self.twins = {p: end for p, end in self.twins.items() if end > self.real_time}
        for kind in self.effects.update(dt):
            ev.append(EffectEnded(kind))
        self.world_time += dt * self.effects.time_scale
        now = self.world_time

        if self.phase is Phase.BREAK and now >= self.break_end:
            ev += self._start_wave()
        if self.phase is Phase.WAVE:
            active = self.active_coops - self.silenced
            self.spawner.rage = self.hp <= B.BOSS_HITS // 2
            self.spawner.feather = self.effects.active(EggKind.FEATHER)
            for egg in self.spawner.update(now, self.eggs, active, self.positions(), self.lives.is_full):
                self.eggs.append(egg)
                ev.append(EggTelegraphed(egg))
            if not self.spawner.spawning(now) and not self.boss:
                self.phase = Phase.DRAIN
        if self.phase in (Phase.WAVE, Phase.DRAIN):
            ev += self._update_hare(now)

        for egg in self.eggs:
            if egg.id not in self._laid and now >= egg.lay_time:
                self._laid.add(egg.id)
                ev.append(EggLaid(egg))

        for egg in sorted((e for e in self.eggs if now >= e.arrival), key=lambda e: e.arrival):
            if not self.eggs:
                break
            ev += self._resolve(egg)
            if self.lives.is_dead:
                self.phase = Phase.LOST
                ev.append(Defeat(self.score))
                return ev

        if self.phase is Phase.DRAIN and not self.eggs:
            ev += self._finish_wave()
        return ev

    # --- волны ---------------------------------------------------------------
    def _prepare_break(self, next_wave: int) -> list[Event]:
        ev: list[Event] = []
        if self.classic:
            self._open_rows = (1, 2)
            return []
        if (next_wave - 1) % B.WAVES_PER_STAGE == 0:
            stage = stage_of(next_wave)
            ev.append(StageStarted(stage))
            new_rows = B.STAGE_OPEN_ROWS[stage]
            for row in new_rows:
                if row not in self._open_rows:
                    ev.append(RowOpened(row))
            self._open_rows = new_rows
            if self.wolf.row not in new_rows:
                old = self.wolf
                self.wolf = Pos(old.side, 1)
                ev.append(WolfMoved(old, self.wolf))
            self.twins = {q: end for q, end in self.twins.items() if q.row in new_rows}
        return ev

    def _start_wave(self) -> list[Event]:
        p = wave_params(self.wave_number, classic=self.classic)
        speed = max(.68, .94 ** self.cycle)
        if self.mode in ("classic", "endless"):
            p = replace(p, interval_start=p.interval_start * speed, interval_end=p.interval_end * speed,
                        roll_time=p.roll_time * speed, special=None)
        if self.classic:
            p = replace(p, stage=1, active_coops=4, open_rows=(1, 2), special_chance=0)
        if self.boss:
            p = replace(p, special=None, duration=float("inf"), roll_time=B.BOSS_ROLL)
        self.params = p
        self.spawner.boss = self.boss
        self.phase = Phase.WAVE
        self.wave_start = self.world_time
        self.max_wave_reached = max(self.max_wave_reached, p.number + self.cycle * B.TOTAL_WAVES)
        self.silenced.clear()
        ev: list[Event] = []
        positions = self.positions()
        self.active_coops &= positions
        free = sorted(positions - self.active_coops, key=_pos_key)
        while len(self.active_coops) < p.active_coops and free:
            pos = free.pop(self.rng.randrange(len(free)))
            self.active_coops.add(pos)
            ev.append(CoopActivated(pos))
        self.spawner.start_wave(p, self.world_time)
        if not (self.hardcore or self.boss or self.classic):
            self._schedule_hare(p.duration)
        ev.insert(0, WaveStarted(p.number, p.stage, p.special))
        return ev

    def _finish_wave(self) -> list[Event]:
        ev = self._hide_hare()
        self.phase = Phase.BREAK
        self.break_end = self.world_time + B.BREAK_DURATION
        if self.boss:
            maximum = 2 if self.hardcore else B.LIVES_MAX_HALVES
            added = self.lives.heal(maximum - self.lives.halves)
            if added:
                ev.append(LifeChanged(self.lives.halves, added))
            self.unlocked |= 1 << self.boss
            if self.clean:
                self.unlocked |= 1 << (4 + self.boss)
            self.say("ОТКРЫТ КОСТЮМ  " + B.SUITS[self.boss])
            self.boss = 0
        elif self.mode in ("adventure", "hardcore") and self.wave_number % 5 == 0:
            self.boss = self.params.stage
            self.hp = B.BOSS_HITS
            self.clean = True
            return ev
        if self.wave_number >= B.TOTAL_WAVES:
            if self.mode in ("adventure", "hardcore"):
                self.phase = Phase.WON
                if self.mode == "adventure":
                    self.unlocked |= 1 << 9
                return ev + [Victory(self.score)]
            self.cycle += 1
            self.wave_number = 0
            self.active_coops.clear()
        self.wave_number += 1
        return ev + self._prepare_break(self.wave_number)

    def say(self, text: str) -> None:
        self.notice = text
        self.notice_until = self.real_time + 2.2

    # --- заяц ----------------------------------------------------------------
    def _schedule_hare(self, duration: float) -> None:
        shows = self.rng.randint(*B.HARE_SHOWS_PER_WAVE)
        slot = duration / shows
        schedule = []
        for i in range(shows):
            length = self.rng.uniform(*B.HARE_DURATION)
            start = self.wave_start + slot * i + self.rng.uniform(0, max(0.0, slot - length))
            schedule += [(start, True), (start + length, False)]
        self._hare_schedule = schedule

    def _update_hare(self, now: float) -> list[Event]:
        ev: list[Event] = []
        while self._hare_schedule and self._hare_schedule[0][0] <= now:
            _, visible = self._hare_schedule.pop(0)
            if visible != self.hare_visible:
                self.hare_visible = visible
                ev.append(HareShown() if visible else HareHidden())
        return ev

    def _hide_hare(self) -> list[Event]:
        self._hare_schedule = []
        if self.hare_visible:
            self.hare_visible = False
            return [HareHidden()]
        return []

    # --- разрешение яиц ------------------------------------------------------
    def _catches(self, egg: Egg) -> tuple[bool, bool]:
        if self.wolf == egg.chute:
            return True, False
        if egg.chute in self.twins or (self.effects.active(EggKind.MIRROR)
                                       and self.wolf.row == egg.chute.row and egg.kind not in DANGER):
            return True, False
        if (
            self.effects.active(EggKind.MAGNET)
            and egg.kind not in DANGER
            and self.wolf.side is egg.chute.side
            and abs(self.wolf.row - egg.chute.row) == 1
        ):
            return True, True
        return False, False

    def _hurt(self, halves: int) -> list[Event]:
        if self.invulnerable or halves <= 0:
            return []
        before = self.lives.halves
        self.clean = False
        self.lives.damage(halves)
        return [LifeChanged(self.lives.halves, self.lives.halves - before)]

    def _reset_combo(self) -> list[Event]:
        lost = self.combo.streak
        return [ComboReset(lost)] if self.combo.reset() else []

    def _resolve(self, egg: Egg) -> list[Event]:
        self.eggs.remove(egg)
        self._laid.discard(egg.id)
        caught, via_magnet = self._catches(egg)
        ev: list[Event] = []

        if egg.kind in DANGER:
            if caught and egg.chute in self.twins:
                del self.twins[egg.chute]
                return [RottenDodged(egg, 0)]
            if caught and self.effects.active(EggKind.STEEL):
                return [RottenDodged(egg, 0)]
            if caught:
                ev.append(RottenCaught(egg))
                if egg.kind is EggKind.BOMB:
                    self.effects.timers.clear()
                    self.twins.clear()
                    self.net = 0
                    self.silenced.clear()
                    self.say("БОМБА! БОНУСЫ СГОРЕЛИ")
                else:
                    ev += self._hurt(B.ROTTEN_DAMAGE_HALVES)
                ev += self._reset_combo()
            else:
                self.score += B.ROTTEN_DODGE_POINTS
                ev.append(RottenDodged(egg, B.ROTTEN_DODGE_POINTS))
            return ev

        saved = not caught and egg.kind in MANDATORY and self.net > 0
        if saved:
            self.net -= 1
        if caught or saved:
            perfect = (not self.classic and self.wolf == egg.chute and
                       self.real_time - self.moved <= B.PERFECT_WINDOW)
            mult = 1 if self.classic else self.combo.multiplier
            gold = egg.kind is EggKind.NORMAL and self.effects.active(EggKind.GILT)
            points = B.POINTS.get("golden" if gold else egg.kind.value, 1) * mult * (2 if perfect else 1)
            self.score += points
            ev.append(EggCaught(egg, points, mult, via_magnet, perfect, saved))
            if self.combo.hit() and not self.classic:
                ev.append(ComboUp(self.combo.multiplier))
            if self.boss and egg.kind in MANDATORY:
                self.hp -= 1
                if self.hp <= 0:
                    self.phase = Phase.DRAIN
                    self.eggs.clear()
                    self._laid.clear()
            if egg.kind is EggKind.NORMAL and not (self.classic or self.hardcore):
                self.omelet = (self.omelet + 1) % B.OMELET_COUNT
                if not self.omelet:
                    self.say("ОМЛЕТ!")
                    if self.lives.is_full:
                        self.score += B.OMELET_SCORE
                    else:
                        ev += self._apply_bonus(EggKind.HEART)
            ev += self._apply_bonus(egg.kind, egg.chute)
            return ev

        if egg.kind in BONUS:
            ev.append(EggMissed(egg, 0))
            return ev
        damage = B.MISS_DAMAGE_WITH_HARE_HALVES if self.hare_visible else B.MISS_DAMAGE_HALVES
        ev.append(EggMissed(egg, 0 if self.invulnerable else damage))
        ev += self._hurt(damage)
        ev += self._reset_combo()
        return ev

    def _apply_bonus(self, kind: EggKind, pos: Pos | None = None) -> list[Event]:
        if kind is EggKind.TWIN:
            pos = pos or self.wolf
            if pos not in self.twins and len(self.twins) >= B.TWIN_LIMIT:
                del self.twins[min(self.twins, key=self.twins.get)]
            self.twins[pos] = self.real_time + B.TWIN_TIME
        if kind is EggKind.NET:
            self.net = B.NET_SAVES
        if kind is EggKind.COSTUME:
            choices = [i for i in range(1, len(B.SUITS)) if not self.unlocked & (1 << i)]
            self.suit = self.rng.choice(choices or [i for i in range(len(B.SUITS)) if i != self.suit])
            self.unlocked |= 1 << self.suit
            self.say("КОСТЮМ  " + B.SUITS[self.suit])
        if kind is EggKind.HEART and not self.hardcore:
            added = self.lives.heal(B.HEART_HEAL_HALVES)
            return [LifeChanged(self.lives.halves, added)] if added else []
        if kind in DURATIONS:
            return [EffectStarted(kind, self.effects.activate(kind))]
        if kind is EggKind.SILENCE:
            candidates = sorted(self.active_coops - self.silenced, key=_pos_key)
            if len(candidates) > B.SILENCE_MIN_ACTIVE:
                pos = self.rng.choice(candidates)
                self.silenced.add(pos)
                return [CoopSilenced(pos)]
        return []
