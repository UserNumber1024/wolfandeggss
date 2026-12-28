"""Проверка интервалов на выходе с жёлоба и в точке ловли."""
from dataclasses import replace
from random import Random

from wolfeggs import balance as B
from wolfeggs.logic.spawner import Spawner
from wolfeggs.logic.types import DANGER, BONUS
from wolfeggs.logic.waves import wave_params
from wolfeggs.logic.wolf import all_positions, distance


def sample(wave, seed, feather=False, boss=False):
    params = wave_params(wave)
    positions = all_positions(params.open_rows)
    active = sorted(positions, key=lambda p: (p.side.value, p.row))[:params.active_coops]
    sp = Spawner(Random(seed))
    if boss:
        sp.boss = params.stage
        params = replace(params, roll_time=B.BOSS_ROLL, special=None)
    sp.start_wave(params, 0)
    pending = []
    for frame in range(int(params.duration * 60)):
        now = frame / 60
        if now < sp.next_spawn:
            continue
        pending = [e for e in pending if e.arrival >= now]
        sp.rage = boss and now >= params.duration / 2
        sp.feather = feather and 6 <= now < 14
        for egg in sp.update(now, pending, active, positions, False):
            yield egg
            pending.append(egg)


if __name__ == "__main__":
    for waves, boss in ((range(1, 6), False), (range(6, 11), False),
                        (range(11, 21), False), ((5, 10, 15, 20), True)):
        total = conflicts = mandatory = early = 0
        pair = None
        closest = float("inf")
        for wave in waves:
            for seed in range(50):
                eggs = [e for e in sample(wave, seed, seed % 2, boss=boss) if e.kind not in DANGER]
                total += len(eggs)
                eggs.sort(key=lambda e: e.arrival)
                for a, b in zip(eggs, eggs[1:]):
                    steps = distance(a.chute, b.chute)
                    gap = b.arrival - a.arrival
                    if gap + 1e-9 < steps * B.HUMAN_STEP_TIME:
                        conflicts += 1
                        mandatory += int(a.kind not in BONUS and b.kind not in BONUS)
                    if steps:
                        required = wave_params(wave).transition_gap(steps)
                        early += int(b.edge_time - a.arrival + 1e-9 < required)
                    if steps and gap < closest:
                        closest = gap
                        pair = (wave, seed, a.kind.value, b.kind.value, round(gap, 4))
        print("boss" if boss else "wave", waves, f"eggs={total} conflicts={conflicts} mandatory={mandatory} early={early} closest={pair}")
