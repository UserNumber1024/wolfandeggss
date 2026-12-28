import json
from types import SimpleNamespace

from web.game_stats import GameStats
from wolfeggs.logic.game import Game, Phase


def recorder():
    events = []
    window = SimpleNamespace(wolfGoal=lambda name, data: events.append((name, json.loads(data))))
    return GameStats(window), events


def test_campaign_stats():
    stats, events = recorder()
    game = Game()
    for _ in range(60):
        stats.observe(game, False)
        game.skip_wave()
        game.update(.016)
    stats.observe(None, False)
    names = [name for name, _ in events]
    assert names[:2] == ["game_ready", "game_start"]
    assert [n for n in names if n.startswith("wave_")] == [f"wave_{i:02}" for i in range(1, 21)]
    assert [n for n in names if n.startswith("boss_")] == [f"boss_{i}_won" for i in range(1, 5)]
    assert names[-2:] == ["boss_4_won", "game_won"]


def test_loss_restart_and_exit():
    stats, events = recorder()
    game = Game(mode="hardcore")
    stats.observe(game, False)
    game.phase, game.real_time, game.score = Phase.LOST, 12.3, 150
    stats.observe(game, True)
    stats.observe(game, True)
    stats.observe(Game(), True)
    stats.observe(None, False)
    assert [name for name, _ in events] == [
        "game_ready", "game_start", "touch_used", "game_lost", "game_start", "game_exit"]
    assert events[3][1] == dict(mode="hardcore", wave=0, boss=0, score=150, seconds=12, touch=1)


def test_missing_bridge():
    stats = GameStats(None)
    stats.observe(Game(), False)
