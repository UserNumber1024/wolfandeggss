from web.touch import target
from wolfeggs import balance
from wolfeggs.gfx.layout import W, chute_point
from wolfeggs.logic.types import Pos, Side


def test_taps_follow_each_sloping_chute():
    for rows in balance.STAGE_OPEN_ROWS.values():
        for side in Side:
            for row in rows:
                goal = Pos(side, row)
                for progress in (0, .25, .5, .75, 1):
                    x, y = chute_point(goal, progress)
                    for dy in (-35, 0, 35):
                        assert target(x, y+dy, rows) == goal


def test_outer_edges_select_open_rows_only():
    for rows in balance.STAGE_OPEN_ROWS.values():
        assert target(0, 80, rows) == Pos(Side.LEFT, rows[0])
        assert target(W-1, 719, rows) == Pos(Side.RIGHT, rows[-1])


def test_touch_frames_do_not_change_keyboard_or_hud(display):
    from wolfeggs.gfx.sprites import Sprites
    from wolfeggs.logic.types import EggKind

    sprites = Sprites()
    for kind in EggKind:
        original = sprites.egg[kind]
        old = sprites.egg_rotated(kind, 3.25)
        expected = tuple(round(n * 1.18) for n in original.get_size())
        assert sprites.play_egg(kind, True).get_size() == expected
        assert sprites.egg_rotated(kind, 3.25, True) is not old
        assert sprites.egg_rotated(kind, 3.25) is old
        assert sprites.egg[kind] is original


def test_touch_highlight_expires_and_keyboard_restores_original_scene(display):
    import pygame as pg
    from types import SimpleNamespace
    from wolfeggs.app import App
    from wolfeggs.screens.play import PlayScreen
    from wolfeggs.logic.types import EggKind, Egg
    from web.touch import Controls

    app = App(headless=True, seed=5)
    screen = PlayScreen(app, 19)
    app.switch(screen)
    g = screen.game
    g.eggs = [Egg(1, g.wolf, EggKind.NORMAL, -1, 2)]
    taps = iter(['T[[210,280]]', 'K'])
    controls = Controls(app, SimpleNamespace(wolfTaps=lambda: next(taps)))

    def frame():
        screen.draw(app.canvas)
        return pg.image.tostring(app.canvas, "RGB")

    original = frame()
    controls.poll()
    assert screen.renderer.touch and screen.renderer._selected == g.wolf
    highlighted = frame()
    screen.renderer._highlight_start -= .16
    assert frame() not in (original, highlighted)
    controls.poll()
    assert not screen.renderer.touch and frame() == original
    assert g.world_time == 0 and g.eggs[0].progress(0) == .5
