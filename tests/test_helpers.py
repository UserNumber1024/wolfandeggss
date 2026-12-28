import json

import pygame as pg

from tools import web_icons
from wolfeggs.gfx import arcade
from wolfeggs.logic.types import Pos, Side


def test_basket_pulse_and_warning(display):
    def render(seconds, mirror):
        surface = pg.Surface((1280, 720), pg.SRCALPHA)
        arcade.basket(surface, Pos(Side.RIGHT, 1), 0, seconds, mirror)
        return surface.get_bounding_rect().width, pg.surfarray.array_alpha(surface).sum()

    large = render(4.75, False)[0]
    small = render(4.25, False)[0]
    assert large > small > render(4.25, True)[0]
    assert render(4.75, True)[0] == render(4.25, True)[0]
    for mirror in (True, False):
        assert 0 < render(1.875, mirror)[1] < render(2, mirror)[1]
        assert render(2, mirror) == render(4, mirror)


def test_home_icons(display, tmp_path):
    web_icons.render(tmp_path)
    manifest = json.loads((tmp_path / "site.webmanifest").read_text(encoding="utf-8"))
    assert manifest["start_url"] == "./"
    assert {(i["sizes"], i["purpose"]) for i in manifest["icons"]} == {
        ("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")}
    for name, size in web_icons.ICONS:
        icon = pg.image.load(str(tmp_path / name))
        assert icon.get_size() == (size, size)
        assert not icon.get_flags() & pg.SRCALPHA
