from wolfeggs.gfx.art import iter_all_grids
from wolfeggs.gfx.sprites import Sprites
from wolfeggs.logic.types import EggKind


def test_all_frames_have_declared_sizes(display):
    s = Sprites()
    assert [f.get_size() for f in s.wolf["idle"]] == [(166, 146)] * 2
    for action, frames in s.wolf.items():
        for i, frame in enumerate(frames):
            assert frame.get_size() == s.wolf_left[action][i].get_size()
            assert frame.get_bounding_rect(150).height > 112
            assert frame.get_at((0, 0)).a == 0
    assert set(s.wolf) == {"idle", "move", "catch", "sad"} and len(s.wolf["idle"]) == 2
    assert set(s.egg) == set(EggKind)


def test_rotation_cache(display):
    s = Sprites()
    a = s.egg_rotated(EggKind.NORMAL, 3)
    assert a is s.egg_rotated(EggKind.NORMAL, 19)  # 19 % 16 == 3


def test_grids_are_rectangular():
    for name, frames in iter_all_grids():
        for g in frames:
            assert len({len(r) for r in g}) == 1, name


def test_normal_and_outlined_egg_sizes(display):
    s = Sprites()
    assert s.egg[EggKind.NORMAL].get_size() == (32, 40)
    assert all(img.get_size() == (36, 44) for k, img in s.egg.items() if k != EggKind.NORMAL)


def test_hud_icons_prescaled(display):
    s = Sprites()
    assert s.hearts_x2["full"].get_width() == 2 * s.hearts["full"].get_width()
    assert set(s.icons_x2) == set(s.icons)


def test_hare_has_whole_body(display):
    s = Sprites()
    assert all(f.get_height() >= 64 for f in s.hare)
