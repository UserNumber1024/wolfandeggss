import pygame
import pytest

from wolfeggs import balance
from wolfeggs.gfx import arcade, atlas
from wolfeggs.gfx.background import BackgroundDirector
from wolfeggs.gfx.layout import HUD_H, W, H, basket_point, chute_point, coop_rect, wolf_anchor
from wolfeggs.gfx.sprites import Sprites
from wolfeggs.logic.types import Pos, Side


@pytest.mark.parametrize("stage", range(1, 5))
def test_visible_rows_and_basket_alignment(display, stage):
    for side in Side:
        for row in balance.STAGE_OPEN_ROWS[stage]:
            pos = Pos(side, row)
            rect = coop_rect(pos)
            assert rect.top >= HUD_H and rect.bottom < H
            assert rect.size == atlas.coops()[stage-1].get_size()
            x, y = chute_point(pos, 1.)
            bx, by = basket_point(pos)
            assert abs(bx-x) <= 10 and by - y == 34
            assert wolf_anchor(pos)[1] + 20 <= H


def test_season_animation_and_independent_clocks(display):
    sprites = Sprites()
    for stage in range(1, 5):
        a = BackgroundDirector(sprites, stage, (1, 2))
        b = BackgroundDirector(sprites, stage, (1, 2))
        assert a.scene.plate is b.scene.plate
        surface = pygame.Surface((W, H))
        a.draw_back(surface)
        before = pygame.image.tobytes(surface, "RGB")
        for _ in range(60):
            a.update(1 / 60, Side.RIGHT)
        assert b.scene.t == 0 and a.scene.clouds[0][0] > b.scene.clouds[0][0]
        a.draw_back(surface)
        assert pygame.image.tobytes(surface, "RGB") != before


def test_all_costumes_and_steel_follow_each_pose(display):
    sprites = Sprites()
    for side, poses in ((Side.LEFT, sprites.wolf_left), (Side.RIGHT, sprites.wolf)):
        for frames in poses.values():
            for frame in frames:
                raw = pygame.image.tobytes(frame, "RGBA")
                for suit in range(len(balance.SUITS)):
                    normal = arcade.dress(frame, suit, side)
                    steel = arcade.dress(frame, suit, side, True)
                    assert not steel.get_locked() and steel.get_size() == normal.get_size()
                    assert steel.get_width() == frame.get_width()
                    # Шапка расширяет кадр только вверх. Ступни остаются на той же отметке.
                    pad = steel.get_height() - frame.get_height()
                    assert (0 < pad <= 48) if suit else pad == 0
                    for image in (normal, steel):
                        feet = image.subsurface(0, image.get_height()-20, image.get_width(), 20)
                        original = frame.subsurface(0, frame.get_height()-20, frame.get_width(), 20)
                        assert pygame.image.tobytes(feet, "RGBA") == pygame.image.tobytes(original, "RGBA")
                    assert pygame.image.tobytes(normal, "RGB") != pygame.image.tobytes(steel, "RGB")
                assert pygame.image.tobytes(frame, "RGBA") == raw


def test_native_hd_render(display):
    from wolfeggs.app import App
    app = App(headless=True, start_stage=4, seed=10)
    r = app.screen.renderer
    assert (W, H) == (1280, 720)
    assert app.canvas.get_size() == app.window.get_size() == r.world.get_size() == (W, H)
    assert r.bg.scene.plate.get_size() == (W + 8, H)
    app.step(1 / 60, [])
    # Полноразмерное изображение содержит разные пиксели внутри блока 2×2.
    sky = pygame.surfarray.array3d(app.canvas)[200:1000, 80:160]
    assert (sky[::2] != sky[1::2]).any()


def test_illustrated_frames(display):
    sprites = Sprites()
    assert len(atlas.hats()) == len(balance.SUITS)-1
    assert len(atlas.bosses()) == len(balance.BOSS_NAMES)*3
    for group in (sprites.egg.values(), atlas.hats(), atlas.bosses(),
                  sprites.bird, sprites.chick, sprites.butterfly, sprites.shell):
        assert len({pygame.image.tobytes(frame, "RGBA") for frame in group}) == len(group)
        for frame in group:
            assert frame.get_at((0, 0)).a == 0
            assert frame.get_bounding_rect(150).height >= frame.get_height() * .8
    assert arcade.raven(0) is not arcade.raven(.12)
