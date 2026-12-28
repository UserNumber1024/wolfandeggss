import random

import pygame
import pytest

from wolfeggs import balance as B
from wolfeggs.app import App
from wolfeggs.logic.game import Game, Phase
from wolfeggs.logic.events import EggCaught, LifeChanged
from wolfeggs.logic.types import Dir, Egg, EggKind as K, MODES, Pos, Side
from wolfeggs.save import SaveData, load, record_result, store
from wolfeggs.screens.play import PlayScreen


def resolve(g, k, pos=None):
    egg = Egg(123, pos or g.wolf, k, g.world_time - 1, 1)
    g.eggs.append(egg)
    return g._resolve(egg)


def test_twin_catches_and_absorbs_one_bomb():
    g = Game()
    pos = g.wolf
    resolve(g, K.TWIN)
    g.move(Dir.RIGHT)
    resolve(g, K.NORMAL, pos)
    assert g.combo.streak == 2 and pos in g.twins
    resolve(g, K.BOMB, pos)
    assert not g.twins and g.combo.streak == 2
    for p in g.positions():
        g.wolf = p
        resolve(g, K.TWIN, p)
    assert len(g.twins) == B.TWIN_LIMIT
    for _ in range(101):
        g.update(.1)
    assert not g.twins


def test_mirror_steel_and_bomb():
    g = Game()
    resolve(g, K.MIRROR)
    resolve(g, K.STEEL)
    resolve(g, K.NORMAL, Pos(Side.RIGHT, 1))
    resolve(g, K.ROTTEN)
    resolve(g, K.BOMB)
    assert g.combo.streak == 3 and g.lives.halves == 10
    g.effects.timers.pop(K.STEEL)
    resolve(g, K.BOMB)
    assert not g.effects.timers and g.combo.streak == 0


def test_net_and_omelet():
    g = Game()
    resolve(g, K.NET)
    for _ in range(B.NET_SAVES + 1):
        resolve(g, K.NORMAL, Pos(Side.RIGHT, 1))
    assert g.net == 0 and g.lives.halves == 8
    for _ in range(B.OMELET_COUNT - B.NET_SAVES):
        resolve(g, K.NORMAL)
    assert g.lives.halves == 10 and g.omelet == 0


def test_perfect_and_gold():
    g = Game()
    g._apply_bonus(K.GILT)
    g.move(Dir.RIGHT)
    e = resolve(g, K.NORMAL)[0]
    assert isinstance(e, EggCaught) and e.perfect and e.points == 10
    g.update(.1)
    g.update(.1)
    assert not resolve(g, K.NORMAL)[0].perfect


def test_hardcore_no_healing():
    g = Game(mode="hardcore")
    resolve(g, K.HEART)
    for _ in range(B.OMELET_COUNT):
        resolve(g, K.NORMAL)
    assert g.lives.halves == 2 and g.omelet == 0
    g._start_wave()
    assert not g._hare_schedule


@pytest.mark.parametrize("stage", range(1, 5))
def test_boss_gate_and_reward(stage):
    g = Game(random.Random(43), start_wave=stage * 5)
    g.lives.halves = 3
    g._finish_wave()
    assert g.lives.halves == 3
    g._start_wave()
    assert g.boss == stage and g.hp == B.BOSS_HITS
    g.update(.01)
    assert g.eggs
    for _ in range(B.BOSS_HITS):
        resolve(g, K.NORMAL)
    events = g.update(.01)
    assert g.lives.is_full
    assert LifeChanged(B.LIVES_MAX_HALVES, B.LIVES_MAX_HALVES - 3) in events
    assert g.unlocked & (1 << stage) and g.unlocked & (1 << (stage + 4))
    assert not g.boss and g.phase is (Phase.WON if stage == 4 else Phase.BREAK)


@pytest.mark.parametrize("mode", ["classic", "endless"])
def test_cycle(mode):
    g = Game(mode=mode, start_wave=20)
    g._start_wave()
    g._finish_wave()
    g._start_wave()
    assert g.cycle == 1 and g.open_rows == (1, 2) and g.max_wave_reached == 21
    assert not g.boss and g.phase is Phase.WAVE


def test_records_and_suits(tmp_path):
    data = SaveData()
    for i, mode in enumerate(MODES, 1):
        assert record_result(data, i, 4, 3, mode)
        assert not record_result(data, i, 4, 3, mode)
    data.unlocked, data.suit = 5, 2
    path = tmp_path / "test.json"
    store(data, path)
    assert load(path) == data
    assert (data.best_score, data.classic, data.endless, data.hardcore) == (1, 2, 3, 4)


@pytest.mark.parametrize("mode", MODES)
def test_mode_and_pause_render(display, mode):
    app = App(headless=True)
    for _ in range(MODES.index(mode)):
        app.step(.01, [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT)])
    app.step(.01, [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)])
    assert isinstance(app.screen, PlayScreen) and app.screen.game.mode == mode
    app.step(.01, [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)])
    assert app.screen.paused


def test_hardcore_boss_restores_only_one_heart():
    g = Game(mode="hardcore", start_wave=5)
    g._finish_wave()
    g._start_wave()
    g.lives.halves = 1
    g.hp = 1
    resolve(g, K.NORMAL)
    g.update(.01)
    assert g.lives.halves == 2


def test_bonus_eggs_roll_in_both_directions(display):
    from wolfeggs.logic.types import BONUS
    from wolfeggs.gfx.sprites import ROTATION_STEPS
    app = App(headless=True, start_stage=1, seed=10)
    screen = app.screen
    game = screen.game
    for side in Side:
        for kind in BONUS:
            game.eggs = [Egg(1, Pos(side, 1), kind, game.world_time - .25, 1)]
            screen.renderer._draw_eggs(app.canvas, game)
            assert (kind, (-side.value * ROTATION_STEPS // 4) % ROTATION_STEPS) in app.sprites._rot
