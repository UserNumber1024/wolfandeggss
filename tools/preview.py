"""Снимки интерфейса v3 без окна и записи сохранений."""
import os
import random
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"
import pygame
from wolfeggs.app import App
from wolfeggs.screens.play import PlayScreen
from wolfeggs.logic.types import EggKind, Pos, Side


def main():
    random.seed(27)
    app = App(seed=27, headless=True)
    directory = Path(__file__).resolve().parents[1] / "docs"
    directory.mkdir(exist_ok=True)

    def shot(name):
        app.screen.draw(app.canvas)
        pygame.image.save(app.canvas, str(directory / (name + ".png")))

    if "--motion" in sys.argv:
        record(app, directory)
        return
    shot("menu")
    from wolfeggs.gfx.arcade import dress, center, GOLD
    from wolfeggs.gfx.trim import panel
    from wolfeggs.balance import SUITS
    s = app.canvas
    s.blit(panel(1280, 720, True), (0, 0))
    center(s, app.font2, "КОСТЮМЫ", 36, GOLD)
    for i, label in enumerate(SUITS):
        x, y = 144 + i % 5 * 248, 304 + i // 5 * 300
        img = dress(app.sprites.wolf["idle"][0], i, Side.RIGHT)
        img = pygame.transform.scale_by(img, 1.2)
        s.blit(img, img.get_rect(midbottom=(x, y)))
        center(s, app.font, label, y + 20, GOLD, x)
    pygame.image.save(s, str(directory / "wardrobe.png"))
    s.blit(panel(1280, 720, True), (0, 0))
    center(s, app.font2, "ЗАЯЦ", 38, GOLD)
    for i, frame in enumerate(sum(app.sprites.wolf.values(), [])):
        img = dress(frame, 6, Side.RIGHT)
        img = pygame.transform.scale_by(img, 1.65)
        s.blit(img, img.get_rect(midbottom=(248 + i % 3 * 392, 378 + i // 3 * 308)))
    pygame.image.save(s, str(directory / "bunny.png"))
    for season, number in zip(("spring", "summer", "autumn", "winter"), (2, 7, 12, 17)):
        from wolfeggs.logic.types import Egg
        ps = PlayScreen(app, number)
        app.switch(ps)
        g = ps.game
        g.invulnerable = True
        for _ in range(310):
            ps.update(1 / 60)
        g.wolf = Pos(Side.RIGHT, 1)
        g.active_coops = set(g.positions())
        g.score = 125
        g.combo.streak = 6
        g.eggs.clear()
        for row in g.open_rows:
            for side in Side:
                pos = Pos(side, row)
                progress = (.35 * row + side.value * .18) % .75 + .08
                kind = EggKind.GOLDEN if row == 1 and side is Side.LEFT else EggKind.NORMAL
                g.eggs.append(Egg(len(g.eggs), pos, kind, g.world_time-progress, 1.))
        r = ps.renderer
        r.bursts.clear()
        r.particles.parts.clear()
        r.dropping.clear()
        r.falling.clear()
        r.floats.items.clear()
        r.chicks.clear()
        r.splats.clear()
        r.wolf_pos = g.wolf
        r.move_t = 1.
        r.hare_show = r.hare_target = 1.
        r.anim = "idle"
        r.cluck.clear()
        shot(season)
    for mode, wave in [("classic", 1), ("adventure", 18), ("hardcore", 15)]:
        ps = PlayScreen(app, wave, mode)
        app.switch(ps)
        g = ps.game
        g.invulnerable = True
        if mode == "hardcore":
            g._finish_wave()
        for _ in range(510):
            ps.update(1 / 60)
        if mode == "adventure":
            g._apply_bonus(EggKind.TWIN, Pos(Side.RIGHT, 2))
            g._apply_bonus(EggKind.MIRROR)
            g._apply_bonus(EggKind.STEEL)
            g._apply_bonus(EggKind.NET)
            g.suit = 4
        shot(mode)
        if mode == "adventure":
            ps.paused = True
            shot("pause")


def record(app, directory):
    """Запись игровых кадров с ботом. Для кодирования WebP нужен Pillow."""
    from PIL import Image
    from wolfeggs.logic.bot import PerfectBot

    board = pygame.Surface((1280, 720))
    frames = []
    for season, wave in enumerate((5, 10, 15, 20)):
        bot = PerfectBot()
        ps = PlayScreen(app, wave)
        app.switch(ps)
        ps.game._finish_wave()
        ps.game.suit = (6, 2, 7, 4)[season]
        for i in range(600):
            if i == 350:
                ps.game._apply_bonus((EggKind.GILT, EggKind.MAGNET, EggKind.MIRROR, EggKind.STEEL)[season])
                if season == 3:
                    ps.game._apply_bonus(EggKind.NET)
                    ps.game._apply_bonus(EggKind.TWIN, Pos(Side.LEFT, 2))
            direction = bot.act(ps.game, 1 / 60)
            if direction:
                ps._process(ps.game.move(direction))
            ps.update(1 / 60)
            if i >= 360 and i % 3 == 0:
                ps.draw(app.canvas)
                if i == 480:
                    tile = pygame.transform.smoothscale(app.canvas, (640, 360))
                    board.blit(tile, (640*(season % 2), 360*(season // 2)))
                raw = pygame.image.tobytes(app.canvas, "RGB")
                frames.append(Image.frombytes("RGB", app.canvas.get_size(), raw))
    pygame.image.save(board, str(directory / "bosses.png"))
    frames[0].save(directory / "seasons.webp", save_all=True, append_images=frames[1:],
                   duration=50, loop=0, quality=90, method=2)


if __name__ == "__main__":
    main()
