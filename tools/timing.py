"""Сравнение длительности бонусов на одинаковых последовательностях яиц."""
from collections import Counter
import random

from wolfeggs import balance as B
from wolfeggs.logic.game import Game, Phase
from wolfeggs.logic.types import EggKind as K, MANDATORY


def sample(time, seed, wave):
    # Волк остаётся на месте для измерения покрытия, без помощи бота.
    g = Game(random.Random(seed), wave, invulnerable=True)
    g._start_wave()
    for _ in range(360):
        g.update(1/60)
    origin = g.wolf
    time += g.world_time
    counts = Counter()
    while g.world_time < time and g.phase is Phase.WAVE:
        for egg in g.eggs:
            if egg.kind in MANDATORY and g.world_time < egg.arrival <= g.world_time + 1/60:
                counts["twin"] += int(egg.chute == origin)
                counts["mirror"] += int(egg.chute.row == origin.row and egg.chute.side != origin.side)
        g.update(1/60)
        g.effects.timers.clear()
        g.silenced.clear()
    return counts


if __name__ == "__main__":
    for duration in sorted({6, B.TIMED["mirror"], B.TWIN_TIME, 12}):
        rows = [sample(duration, seed, wave) for seed in range(30) for wave in (2, 8, 13, 19)]
        for kind in ("twin", "mirror"):
            print(f"{duration}s {kind}: mean={sum(r[kind] for r in rows)/len(rows):.2f} "
                  f"empty={sum(not r[kind] for r in rows)/len(rows):.1%}")
