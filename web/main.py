# /// script
# dependencies = ["pygame-ce", "numpy"]
# ///
"""Browser game with keyboard and touch controls."""
import asyncio
import os
import platform
import time
import traceback

log = platform.window.console.log


def prepare_browser(app):
    """Keep SDL and rendering changes confined to the WebAssembly process."""
    import math
    from functools import lru_cache
    from types import SimpleNamespace

    import pygame
    from wolfeggs.gfx.atlas import hats
    from wolfeggs.gfx.background import prebuild_scenes
    from wolfeggs.gfx.weather import Weather

    prebuild_scenes(app.sprites)
    hats()
    draw_original = Weather.draw

    @lru_cache(maxsize=16)
    def particle(kind, wide):
        # Render the original particle once per shape, including its alpha.
        # All shapes fit in 10x10 with a two-pixel inset for leaf highlights.
        tile = pygame.Surface((10, 10), pygame.SRCALPHA)
        phase = 1.0 if wide else 4.0
        if kind == "snow":
            phase = 4.0 if wide else 1.0
        sample = SimpleNamespace(t=0, parts=[(kind, 2, 2, 0, 0, phase)], _layer=tile.copy())
        draw_original(sample, tile)
        return tile

    def draw_weather(weather, surface):
        for kind, x, y, _, _, phase in weather.parts:
            wide = phase > 3.5 if kind == "snow" else math.sin(weather.t * 4 + phase) > 0
            surface.blit(particle(kind, wide), (int(x) - 2, int(y) - 2))

    Weather.draw = draw_weather


async def play():
    platform.window.bootPhase("scene")
    log("PILOT ready")
    os.environ["PYGAME_BLEND_ALPHA_SDL2"] = "1"
    import pygame
    from wolfeggs.gfx import atlas

    def packed_frames(name, columns, sizes):
        sheet = pygame.image.load(str(atlas.ASSETS / (name + ".png"))).convert_alpha()
        w = sheet.get_width() // columns
        h = sheet.get_height() // (len(sizes) // columns)
        return [sheet.subsurface((i % columns * w, i // columns * h), size).copy()
                for i, size in enumerate(sizes)]

    atlas.frames = packed_frames
    from wolfeggs.app import App
    log("PILOT imports")
    app = App(headless=True)
    prepare_browser(app)
    from browser_services import install
    install(app)
    platform.window.bootPhase("ready")
    log("PILOT loaded")
    app.canvas = app.window
    from touch import Controls
    controls = Controls(app, platform.window)
    from game_stats import GameStats
    stats = GameStats(platform.window)
    start = previous = time.perf_counter()
    frames = 0
    rate = 0
    show_rate = False
    while True:
        now = time.perf_counter()
        events = pygame.event.get()
        if any(e.type == pygame.KEYDOWN and e.key == pygame.K_f for e in events):
            show_rate = not show_rate
        controls.poll()
        app.step(now - previous, events)
        stats.observe(getattr(app.screen, "game", None), controls.active)
        controls.draw()
        if not app.running:
            from wolfeggs.screens.title import TitleScreen
            app.running = True
            app.switch(TitleScreen(app))
        if show_rate:
            app.window.blit(app.font.render(f"FPS {rate}", (255, 255, 255), (0, 0, 0)), (12, 680))
        pygame.display.flip()
        previous = now
        frames += 1
        if now - start >= 2:
            rate = round(frames / (now-start))
            log(f"PILOT {type(app.screen).__name__} {frames / (now-start):.1f}")
            start, frames = now, 0
        await asyncio.sleep(0)


async def main():
    try:
        await play()
    except Exception:
        for line in traceback.format_exc().splitlines():
            log("PILOT " + line)
        raise


asyncio.run(main())
