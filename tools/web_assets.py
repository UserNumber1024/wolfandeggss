"""Pack the exact desktop animation frames into compact browser sheets."""
import os

def pack(directory):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame as pg
    from wolfeggs.gfx import atlas, sprites
    from wolfeggs.gfx.layout import W, H

    directory.mkdir(exist_ok=True, parents=True)
    pg.display.init()
    pg.display.set_mode((1, 1))
    original = atlas.frames

    def capture(name, columns, sizes):
        tiles = original(name, columns, sizes)
        width = max(w for w, h in sizes)
        height = max(h for w, h in sizes)
        sheet = pg.Surface((width * columns, height * (len(tiles)//columns)), pg.SRCALPHA)
        for i, tile in enumerate(tiles):
            # Copy all RGBA channels, including colour under transparent pixels.
            sheet.blit(tile, (i % columns * width, i // columns * height), special_flags=pg.BLEND_RGBA_ADD)
        pg.image.save(sheet, str(directory / (name + ".png")))
        return tiles

    atlas.frames = sprites.frames = capture
    try:
        for factory in (atlas.actors, atlas.clouds, atlas.coops, atlas.kit, atlas.extras,
                        atlas.hats, atlas.bosses, atlas.beams, sprites.shells):
            factory.cache_clear()
            factory()
        for stage, name in enumerate(atlas.SEASONS, 1):
            pg.image.save(atlas.landscape(stage, (W + 8, H)), str(directory / (name + ".png")))
    finally:
        atlas.frames = sprites.frames = original
        pg.display.quit()
