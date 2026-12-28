"""Отрисовка игры и визуальные реакции на события (spec 4.5, 5.9)."""

from __future__ import annotations

import math
import sys
import random
from typing import Sequence

import pygame

from .. import balance as B
from ..logic.events import (
    ComboReset, ComboUp, CoopSilenced, Defeat, EggCaught, EggMissed, EggTelegraphed, Event, HareHidden,
    HareShown, LifeChanged, RottenCaught, RottenDodged, RowOpened, StageStarted, WaveStarted,
)
from ..logic.game import Game
from ..logic.types import MANDATORY, Egg, EggKind, Pos, Side, SpecialWave
from . import texts, arcade
from .background import BackgroundDirector
from .effects_colors import COMBO_COLORS, PARTICLE_COLORS
from .font import PixelFont
from .hud import HEARTS_X, Banner, draw_hud
from .juice import FloatingTexts, HitStop, Particles, Shake
from .layout import (
    BASKET_ABOVE_FEET, BASKET_DX, COOP_DOOR_CX, COOP_THRESHOLD_Y, GROUND_Y, H, HUD_H, ROW_Y, W, WOLF_X, basket_point, chute_point, coop_rect, wolf_anchor,
)
from . import scenery
from .atlas import extras, kit
from .sprites import ROTATION_STEPS, Sprites
from .weather import Weather

MOVE_TIME = 0.09
GLINT_TIME = .15
EGG_LIFT = 20  # яйцо катится поверх жёлоба
FALL_GRAVITY = 1800.0
HARE_STAND_X = 88  # заяц выбегает слева и садится в левом нижнем углу
HARE_SPEED = 4.0  # скорость выбегания (доля пути в секунду)
FLASH_TIME = 0.15


class GameRenderer:
    def __init__(self, sprites: Sprites, font: PixelFont, stage: int, open_rows: Sequence[int]):
        self.sprites = sprites
        self.font = font
        self.touch = False
        self._selected = None
        self._highlight_start = 0.
        self._timer_font = PixelFont(3)
        self._contact = pygame.Surface((36, 10), pygame.SRCALPHA)
        pygame.draw.ellipse(self._contact, (22, 12, 35, 100), (0, 0, 36, 9))
        pygame.draw.ellipse(self._contact, (22, 12, 35, 175), (7, 1, 22, 6))
        self.font2 = PixelFont(4)
        self.font3 = PixelFont(6)
        self.bg = BackgroundDirector(sprites, stage, open_rows)
        self.weather = Weather(stage)
        self.shake = Shake()
        self.hitstop = HitStop()
        self.particles = Particles()
        self.floats = FloatingTexts(self.font2)
        self.banner = Banner()
        self.world = pygame.Surface((W, H))
        self.t = 0.0
        self.boss_pose = self.pose_until = 0
        self.spirits = []
        self.bursts = []
        self.heart_flash = 0.0
        self.low_pulse = 0.0
        # волк
        self.wolf_pos: Pos | None = None
        self.wolf_from: tuple[float, float] | None = None
        self.move_t = 1.0
        self.anim, self.anim_t = "idle", 0.0
        self.blink_t = 2.5
        # объекты сцены
        self.cluck: dict[Pos, float] = {}
        self.falling: list[dict] = []
        self.chicks: list[list] = []  # x, y, vx, t
        self.splats: list[list] = []  # x, t, kind
        self.dropping: list[dict] = []  # пойманные яйца падают в корзину
        self.sound_queue: list[tuple[str, int]] = []  # звуки, которые случаются позже события
        self.flash = 0.0
        self.hare_show = 0.0
        self.hare_target = 0.0

    # --- события -> визуал и звуковые команды ------------------------------
    def handle(self, events: Sequence[Event], game: Game) -> list[tuple[str, int]]:
        sounds: list[tuple[str, int]] = []
        for e in events:
            if isinstance(e, EggCaught):
                sounds += self._on_catch(e, game)
            elif isinstance(e, EggMissed):
                self._drop(e.egg, game)
                self.cluck[e.egg.chute] = .42
                if e.damage_halves > 0:  # шлепок и писк — при ударе о землю (_splat)
                    self.shake.add(3, 0.15)
                    self.heart_flash = 0.6
                    self._set_anim("sad", 0.4)
                    sounds.append(("life_lost", 0))
            elif isinstance(e, RottenCaught):
                self._drop_into_basket(e.egg, game)
                x, y = basket_point(e.egg.chute)
                if e.egg.kind is EggKind.BOMB:
                    self.particles.burst(x, y, (255, 104, 42), 42, 105, .6, gravity=55, size=3)
                    self.bursts.append((self.t, x, y, EggKind.BOMB))
                    self.shake.add(5, .25)
                    self._set_anim("sad", .38)
                    sounds.append(("rotten_caught", 0))
                    continue
                self.particles.burst(x, y - 8, (120, 170, 60), 18, 50, 0.7, gravity=-30, size=2)
                self.shake.add(3, 0.15)
                self.heart_flash = 0.6
                self._set_anim("sad", 0.4)
                sounds += [("rotten_caught", 0), ("life_lost", 0)]
            elif isinstance(e, RottenDodged):
                if not e.points:
                    self.particles.burst(*basket_point(e.egg.chute), arcade.BLUE, 12, 46, .4)
                    continue
                self._drop(e.egg, game)
                x, y = chute_point(e.egg.chute, 1.0)
                self.floats.spawn(f"+{e.points}", x, y - 36, (170, 170, 180))
                sounds.append(("rotten_dodged", 0))
            elif isinstance(e, ComboUp):
                self.floats.spawn(texts.COMBO.format(n=e.multiplier), W - 80, HUD_H + 20, COMBO_COLORS[e.multiplier])
                self.hitstop.trigger(0.05)
                sounds.append(("combo_up", 0))
            elif isinstance(e, ComboReset):
                if e.lost_streak >= 5:
                    self.floats.spawn(texts.COMBO.format(n=1), W - 80, HUD_H + 20, (150, 150, 160))
                    sounds.append(("combo_reset", 0))
            elif isinstance(e, EggTelegraphed):
                if game.boss and self.t >= self.pose_until:
                    self.boss_pose, self.pose_until = 1, self.t + .4
                self.cluck[e.egg.origin or e.egg.chute] = B.TELEGRAPH_TIME + 0.25
                sounds.append(("cluck", 0))
            elif isinstance(e, WaveStarted):
                sub = texts.GOLD_RUSH if e.special is SpecialWave.GOLD_RUSH else None
                if game.boss:
                    self.banner.show(B.BOSS_NAMES[game.boss-1], "ЛОВИ ЯЙЦА")
                else:
                    self.banner.show(texts.WAVE.format(n=e.number + game.cycle * B.TOTAL_WAVES), sub)
                sounds.append(("wave_start", 0))
            elif isinstance(e, StageStarted):
                self.banner.show(texts.STAGE.format(n=e.stage, name=B.STAGE_NAMES[e.stage]))
                if e.stage == 1:
                    self.bg.row_reveal.update({0: 0., 3: 0.})
                self.bg.set_stage(e.stage)
                self.weather.set_stage(e.stage)
                sounds.append(("stage_start", 0))
            elif isinstance(e, RowOpened):
                self.bg.open_row(e.row)
                self.hitstop.trigger(0.06)
                sounds.append(("row_open", 0))
            elif isinstance(e, CoopSilenced):
                r = coop_rect(e.pos)
                self.particles.burst(r.centerx, r.centery, (190, 160, 255), 14, 40, 0.8, gravity=-20, size=2)
            elif isinstance(e, HareShown):
                self.hare_target = 1.0
                sounds.append(("hare", 0))
            elif isinstance(e, HareHidden):
                self.hare_target = 0.0
            elif isinstance(e, LifeChanged):
                if e.delta < 0 and e.halves <= 2:  # последние сердца — крупный отклик
                    self.hitstop.trigger(0.07)
                    self.flash = FLASH_TIME
                if e.delta > 0:
                    self.floats.spawn("♥", HEARTS_X + 18 + ((e.halves - 1) // 2) * 38, HUD_H + 8, (255, 110, 150))
            elif isinstance(e, Defeat):
                self._set_anim("sad", 99.0)
        return sounds

    def _on_catch(self, e: EggCaught, game: Game) -> list[tuple[str, int]]:
        kind = e.egg.kind
        x, y = basket_point(game.wolf if e.via_magnet else e.egg.chute)
        if kind is EggKind.GHOST:
            delay = 0 if e.net or e.egg.feather else .18
            self.spirits.append((self.t + delay, x, 640 if e.net else y))
        color = PARTICLE_COLORS.get(kind, arcade.rim(kind))
        if game.boss and kind in MANDATORY:
            self.boss_pose, self.pose_until = 2, self.t + .25
        if not game.classic and (e.perfect or kind is not EggKind.NORMAL or e.net):
            self.bursts.append((self.t, x, 640 if e.net else y,
                                EggKind.GOLDEN if e.perfect else kind))
        if e.net:
            self.particles.burst(x, 640, arcade.MINT, 14, 45, .45)
            self.floats.spawn("СЕТКА", x, 620, arcade.MINT)
            self.chicks.append([x, GROUND_Y - 18, 84, 0.])
            return [("chick", 0)]
        if e.perfect:
            self.floats.spawn("ИДЕАЛЬНО!", x, y - 82, arcade.GOLD)
            self.particles.burst(x, y, arcade.GOLD, 18, 68, .45)
            self.sound_queue.append(("catch_golden", 0))
        if game.wolf == e.egg.chute or e.via_magnet:
            self._set_anim("catch", 0.24)
        if not e.egg.feather:
            self._drop_into_basket(e.egg, game)
        self.particles.burst(x, y - 8, color, 4 if kind is EggKind.NORMAL else 14, 45, 0.5, size=1 if kind is EggKind.NORMAL else 2)
        self.floats.spawn(f"+{e.points}", x, y - 44, COMBO_COLORS[e.multiplier])
        if kind is EggKind.NORMAL:
            return [("catch", min(game.combo.streak // 3, 7))]
        if kind is EggKind.GOLDEN:
            self.hitstop.trigger(0.06)
            self.particles.burst(x, y - 12, (255, 250, 200), 10, 80, 0.4, gravity=0)
        if kind is EggKind.HEART:
            self.hitstop.trigger(0.05)
        if kind not in PARTICLE_COLORS:
            return [("catch", 4)]
        return [(f"catch_{kind.value}", 0)]

    def _drop(self, egg: Egg, game: Game) -> None:
        x, y = chute_point(egg.chute, 1.0)
        self.falling.append({"kind": egg.kind, "x": x + egg.chute.side.value * -8, "y": y - EGG_LIFT,
                             "vy": 0.0, "vx": egg.chute.side.value * -60.0, "rot": 0.0})

    def _drop_into_basket(self, egg: Egg, game: Game) -> None:
        x, y = chute_point(egg.chute, 1.0)
        bx, by = basket_point(egg.chute)
        self.dropping.append({"kind": egg.kind, "x": x, "y": y - EGG_LIFT, "vy": 80.0,
                              "vx": (bx-x) / .19, "target": by - 4})

    def drain_sounds(self) -> list[tuple[str, int]]:
        """Звуки, привязанные к анимации (удар яйца о землю), — забрать и проиграть."""
        out, self.sound_queue = self.sound_queue, []
        return out

    def hare_rect(self, show: float) -> pygame.Rect:
        """Заяц выбегает из-за левого края и садится целиком на землю."""
        img = self.sprites.hare[0]
        w, h = img.get_size()
        k = 1 - (1 - max(0.0, min(1.0, show))) ** 2
        x = int(-w + (HARE_STAND_X + w) * k)
        return pygame.Rect(x, GROUND_Y - h, w, h)

    def _set_anim(self, name: str, dur: float) -> None:
        if self.anim == "sad" and self.anim_t > 1.0 and name != "sad":
            return
        self.anim, self.anim_t = name, dur

    # --- обновление ---------------------------------------------------------
    def update(self, real_dt: float, game: Game) -> None:
        dt = real_dt
        self.t += dt
        self.spirits = [sp for sp in self.spirits if self.t - sp[0] < arcade.SPIRIT_TIME]
        self.bursts = [b for b in self.bursts if self.t - b[0] < .42]
        self.hitstop.update(dt)
        self.shake.update(dt)
        self.particles.update(dt)
        self.floats.update(dt)
        self.banner.update(dt)
        self.heart_flash = max(0.0, self.heart_flash - dt)
        self.flash = max(0.0, self.flash - dt)
        for d in self.dropping:
            d["x"] += d["vx"] * dt
            d["vy"] += FALL_GRAVITY * dt
            d["y"] += d["vy"] * dt
        self.dropping = [d for d in self.dropping if d["y"] < d["target"]]
        if not game.classic:
            self.bg.scene.prepare_dusk()
        self.bg.set_wind(0.15 if game.params.stage == 4 else 0.05)
        stage_level = ((game.params.number - 1) % B.WAVES_PER_STAGE) / (B.WAVES_PER_STAGE - 1)
        self.weather.set_intensity(stage_level * 0.7 + game.wave_progress * 0.3)
        self.bg.update(dt, game.wolf.side)
        self.weather.update(dt)

        # волк: догоняющая анимация перехода
        if self.wolf_pos != game.wolf:
            if self.wolf_pos is not None:
                self.wolf_from = self._wolf_xy()
                self.move_t = 0.0
                if self.anim not in ("catch", "sad"):
                    self._set_anim("move", MOVE_TIME + 0.05)
            self.wolf_pos = game.wolf
        self.move_t = min(1.0, self.move_t + dt / MOVE_TIME)
        self.anim_t -= dt
        if self.anim_t <= 0 and self.anim != "idle":
            self.anim = "idle"
        self.blink_t -= dt
        if self.blink_t < -0.12:
            self.blink_t = random.uniform(2.0, 4.5)

        for pos in list(self.cluck):
            self.cluck[pos] -= dt
            if self.cluck[pos] <= 0:
                del self.cluck[pos]

        for f in self.falling:
            f["vy"] += FALL_GRAVITY * dt
            f["y"] += f["vy"] * dt
            f["x"] += f["vx"] * dt
            f["rot"] += dt * 12
        landed = [f for f in self.falling if f["y"] >= GROUND_Y]
        self.falling = [f for f in self.falling if f["y"] < GROUND_Y]
        for f in landed:
            self._splat(f)

        for sp in self.splats:
            sp[1] += dt
        self.splats = [sp for sp in self.splats if sp[1] < 1.2]
        for c in self.chicks:
            c[0] += c[2] * dt
            c[3] += dt
        self.chicks = [c for c in self.chicks if -12 < c[0] < W + 12]

        step = HARE_SPEED * dt
        self.hare_show += max(-step, min(step, self.hare_target - self.hare_show))
        low = game.lives.halves <= 2 and game.lives.halves > 0
        self.low_pulse = (self.low_pulse + dt) if low else 0.0

    def _splat(self, f: dict) -> None:
        x = f["x"]
        kind = f["kind"]
        color = (130, 190, 60) if kind is EggKind.ROTTEN else (255, 214, 70)
        self.particles.burst(x, GROUND_Y - 4, color, 10, 60, 0.5, size=2, up=60)
        self.particles.burst(x, GROUND_Y - 4, (250, 248, 236), 8, 70, 0.5, up=80)
        self.splats.append([x, 0.0, kind])
        self.sound_queue.append(("splat", 0))
        if kind in MANDATORY:
            self.sound_queue.append(("chick", 0))
            direction = -1 if x < W / 2 else 1
            self.chicks.append([x, GROUND_Y - 18, direction * 110.0, 0.0])

    # --- отрисовка ----------------------------------------------------------
    def _wolf_xy(self) -> tuple[float, float]:
        tx, ty = wolf_anchor(self.wolf_pos)
        if self.wolf_from is None or self.move_t >= 1.0:
            return float(tx), float(ty)
        k = 1 - (1 - self.move_t) ** 2
        fx, fy = self.wolf_from
        return fx + (tx - fx) * k, fy + (ty - fy) * k

    def draw(self, surf: pygame.Surface, game: Game) -> None:
        ox, oy = self.shake.offset
        direct = sys.platform == "emscripten" and not (ox or oy or game.classic)
        world = surf if direct else self.world
        if game.classic:
            world.fill((186, 197, 149))
        else:
            ages = [(self.t-start, x, y) for start, x, y in self.spirits if self.t >= start]
            self.bg.scene.dusk = max(
                (min(1., age/.25, (arcade.SPIRIT_TIME-age)/.55) for age, _, _ in ages),
                default=0.,
            )
            self.bg.draw_back(world, self.touch)
            self.weather.draw(world)
            for age, x, y in ages:
                arcade.draw_spirit(world, x, y, age)
        self._draw_rig(world, game)
        self._draw_eggs(world, game)
        self._draw_wolf(world, game)
        self._draw_ground_life(world)
        self.particles.draw(world)
        arcade.helpers(world, game, self._timer_font if self.touch else self.font, self.t)
        for start, x, y, kind in self.bursts:
            progress = (self.t - start) / .42
            if kind is EggKind.BOMB:
                blast = pygame.transform.scale_by(kit()[11], .45 + progress)
                blast.set_alpha(min(255, int(420*(1-progress))))
                world.blit(blast, blast.get_rect(center=(x, y)))
            else:
                radius = 20 + 40*progress
                star = kit()[9 if kind is EggKind.GOLDEN else 10]
                img = pygame.transform.scale_by(star, 1-progress*.95)
                for i in range(6):
                    a = math.tau*i/6 + progress
                    world.blit(img, img.get_rect(center=(x+radius*math.cos(a), y+radius*math.sin(a))))
        if game.classic:
            # Четыре тона ЖК-экрана сохраняют детали внутри силуэтов.
            import numpy as np
            if not hasattr(self, "_lcd"):
                colors = [(38, 51, 41), (88, 104, 72), (186, 197, 149), (209, 219, 171)]
                self._lcd = np.array([world.map_rgb(colors[g // 70]) for g in range(256)], dtype=np.uint32)
            green = pygame.surfarray.pixels_green(world)
            pixels = pygame.surfarray.pixels2d(world)
            pixels[:] = self._lcd[green]
            del green, pixels
        else:
            self.bg.draw_front(world)
        self.floats.draw(world)
        if not direct:
            if ox or oy:
                surf.fill((0, 0, 0))
            surf.blit(world, (2 * ox, 2 * oy))
        draw_hud(surf, game, self.font2, self.sprites, self.heart_flash, self.t)
        arcade.status(surf, game, self.font, self.sprites, self.t,
                      self.boss_pose if self.t < self.pose_until else 0,
                      self._timer_font if self.touch else None)
        self.banner.draw(surf, self.font3, self.font2)
        if self.low_pulse > 0:
            a = int(60 + 50 * math.sin(self.low_pulse * 5))
            vign = pygame.Surface((W, H), pygame.SRCALPHA)
            pygame.draw.rect(vign, (200, 20, 40, a), (0, 0, W, H), 20)
            surf.blit(vign, (0, 0))
        if self.flash > 0:
            white = pygame.Surface((W, H), pygame.SRCALPHA)
            white.fill((255, 255, 255, int(120 * self.flash / FLASH_TIME)))
            surf.blit(white, (0, 0))

    def _rig(self) -> dict:
        return scenery.rig_for(self.bg.stage)

    def highlight(self, pos):
        self._selected = pos
        self._highlight_start = self.t

    def _glint(self, s, pos):
        phase = (self.t - self._highlight_start) / GLINT_TIME
        if not 0 <= phase < 1:
            return
        # A warm edge and a moving glint stay behind the eggs.
        x, y = chute_point(pos, .04)
        end = chute_point(pos, 1)
        pygame.draw.line(s, (255, 195, 53), (x, y+5), (end[0], end[1]+5),
                         max(1, round(6*(1-phase))))
        x, y = chute_point(pos, max(.04, phase-.28))
        u, v = chute_point(pos, min(1., phase+.22))
        pygame.draw.line(s, (255, 249, 167), (x, y+5), (u, v+5), 4)
        arcade.sparkle(s, u, v+5, self.t, True)

    def _draw_rig(self, s: pygame.Surface, game: Game) -> None:
        reveal = self.bg.row_reveal
        rows = [r for r in range(4) if reveal[r] > 0]
        if not rows:
            return
        rig = self._rig()
        top = wolf_anchor(Pos(Side.RIGHT, min(rows)))[1]
        pole = rig["pole"]
        height = GROUND_Y - top
        if height > 0:
            # При открытии верхнего яруса нижнее крепление остаётся на земле.
            s.blit(pole, (WOLF_X - pole.get_width() // 2, top),
                   (0, pole.get_height()-height, pole.get_width(), height))
        for r in rows:
            k = reveal[r]
            plat = rig["platform"]
            pw = max(1, int(plat.get_width() * k))
            img = plat if k >= 1 else pygame.transform.scale(plat, (pw, plat.get_height()))
            fy = wolf_anchor(Pos(Side.RIGHT, r))[1]
            # За головой планка не должна выглядеть продолжением морды.
            if game.wolf.row == r + 1 and not game.classic:
                img = img.copy()
                img.set_alpha(66)
            s.blit(img, (WOLF_X - pw // 2, fy - 2))
            for side in Side:
                pos = Pos(side, r)
                # жёлоб выдвигается от курятника к центру
                chute = rig["chute"][side]
                cw = chute.get_width()
                vis = max(1, int(cw * k))
                x0, y0 = chute_point(pos, 0.0)
                if side is Side.LEFT:
                    s.blit(chute, (int(x0), int(y0)), (0, 0, vis, chute.get_height()))
                else:
                    s.blit(chute, (int(x0) - vis + 1, int(y0)), (cw - vis, 0, vis, chute.get_height()))
                if self.touch and self._selected == pos and k >= 1:
                    self._glint(s, pos)
                # курятник «вырастает» от земли
                rect = coop_rect(pos)
                img = rig["coop"][side]
                if k < 1:
                    img = pygame.transform.scale(img, (img.get_width(), max(1, int(img.get_height() * k))))
                s.blit(img, (rect.x, rect.bottom - img.get_height()))
                if k >= 1:
                    self._draw_hen(s, game, pos, rect)

    def _draw_hen(self, s: pygame.Surface, game: Game, pos: Pos, rect: pygame.Rect) -> None:
        if pos not in game.active_coops:
            return
        frames = self.sprites.hen if pos.side is Side.LEFT else self.sprites.hen_left
        clucking = pos in self.cluck
        anim = frames["cluck" if clucking else "idle"]
        i = int(self.t * 9) % 2 if clucking else int((self.t + pos.row * .7 + pos.side.value) % 6 < .22)
        if pos in game.silenced:
            i, anim = 1, frames["idle"]
        img = anim[i]
        door_cx = rect.x + COOP_DOOR_CX if pos.side is Side.LEFT else rect.right - COOP_DOOR_CX
        hx = door_cx - img.get_width() // 2
        hy = rect.y + COOP_THRESHOLD_Y + 2 - img.get_height() - int(clucking and not i) * 4
        if pos in game.silenced:
            img = img.copy()
            img.fill((90, 80, 120), special_flags=pygame.BLEND_RGB_MULT)
            z = self.font.render("Z", (200, 190, 255), (20, 16, 28))
            bob = int(math.sin(self.t * 3) * 2)
            s.blit(img, (hx, hy))
            s.blit(z, (hx + img.get_width() // 2, hy - 20 + bob))
            s.blit(z, (hx + img.get_width() // 2 + 12, hy - 32 - bob))
            return
        s.blit(img, (hx, hy))

    def _draw_eggs(self, s: pygame.Surface, game: Game) -> None:
        now = game.world_time
        lift = EGG_LIFT + (4 if self.touch else 0)
        for egg in game.eggs:
            if now < (egg.split_at or egg.lay_time):
                continue
            p = egg.progress(now)
            if game.classic and egg.kind is EggKind.NORMAL:
                p = math.floor(p * B.CLASSIC_STEPS) / B.CLASSIC_STEPS
            x, y, roll = arcade.route(s, self.sprites, egg, now, p)
            kind = EggKind.GOLDEN if egg.kind is EggKind.NORMAL and game.effects.active(EggKind.GILT) else egg.kind
            steps = 24 if kind in (EggKind.NORMAL, EggKind.GOLDEN) else ROTATION_STEPS
            # Четверти шага дают плавный оборот даже на медленных жёлобах.
            angle = round(roll * steps * 4) / 4
            img = self.sprites.egg_rotated(kind, angle, self.touch)
            airborne = egg.origin and .27 < p < .59 and kind is not EggKind.RETURN
            if self.touch and p < 1 and not airborne and kind is not EggKind.GHOST:
                s.blit(self._contact, (round(x)-18, round(y)-2))
            if kind in (EggKind.NORMAL, EggKind.GOLDEN) and not game.classic and p < 1:
                sign = egg.chute.side.value
                for j, dy in enumerate((-6, 2)):
                    x1 = round(x) + sign * (lift + 6 + 2*j)
                    length = 10 + int((self.t * 30 + j * 4) % 8)
                    pygame.draw.line(s, (255, 252, 221), (x1, round(y)-lift+dy),
                                     (x1+sign*length, round(y)-lift+dy-2), 2)
            if kind is EggKind.GHOST:
                y -= arcade.ghost_effect(s, x, y-lift, egg, now, p)
                img = img.copy()
                img.set_alpha(228 + round(18 * math.cos(now * 8)))
            if kind is EggKind.SPLIT and p < B.SPLIT_POINT:
                img = pygame.transform.scale_by(img, (48 / 36, 1))
            # После поворота прозрачные поля меняются, опираемся на скорлупу.
            bottom = img.get_bounding_rect(min_alpha=128).bottom
            s.blit(img, (round(x - img.get_width() / 2), round(y) + 2 - bottom))
            if kind is EggKind.GOLDEN:
                for i in range(3):
                    a = self.t * 2 + i * math.tau/3
                    arcade.sparkle(s, x+(lift+4)*math.cos(a), y-lift+(lift+4)*math.sin(a), a, True)
            elif kind in (EggKind.ICE, EggKind.STEEL, EggKind.MIRROR):
                arcade.sparkle(s, x+10, y-lift-12, self.t)
            elif egg.feather:
                s.blit(extras()[10], (round(x)-8, round(y)-54))
        # Adjust the rendered centre only. Drop timing also controls catch sounds.
        extra = lift - EGG_LIFT
        for f in self.falling:
            img = self.sprites.egg_rotated(f["kind"], int(f["rot"]), self.touch)
            s.blit(img, (int(f["x"] - img.get_width() / 2), int(f["y"] - img.get_height() / 2 - extra)))
        for d in self.dropping:
            img = self.sprites.play_egg(d["kind"], self.touch)
            s.blit(img, (int(d["x"] - img.get_width() / 2), int(d["y"] - img.get_height() / 2 - extra)))

    def _draw_wolf(self, s: pygame.Surface, game: Game) -> None:
        if self.wolf_pos is None:
            self.wolf_pos = game.wolf
        x, y = self._wolf_xy()
        side = self.wolf_pos.side
        frames = self.sprites.wolf if side is Side.RIGHT else self.sprites.wolf_left
        if self.anim == "idle":
            img = frames["idle"][1 if self.blink_t < 0 else 0]
            bob = 2 if math.sin(self.t * 2.6) > 0.3 else 0
        elif self.anim == "move":
            img = frames["move"][0]
            bob = -round(12 * math.sin(self.move_t * math.pi))
        elif self.anim == "catch":
            img = frames["catch"][0 if self.anim_t > 0.06 else 1]
            bob = 0
        else:
            img = frames["sad"][0]
            bob = 0
        img = arcade.dress(img, game.suit, side, game.effects.active(EggKind.STEEL))
        # Отступ до лапы определяется положением корзины в кадре.
        anchor = img.get_width() - 30 - BASKET_DX
        body = anchor if side is Side.RIGHT else img.get_width() - anchor
        s.blit(img, (round(x) - body, round(y) - img.get_height() + bob))
        bx, by = x + side.value * BASKET_DX, y + bob - BASKET_ABOVE_FEET
        if game.effects.active(EggKind.STEEL):
            arcade.sparkle(s, bx + 21*math.sin(self.t*4), by-14, self.t)
        if game.effects.active(EggKind.MAGNET):
            bolt = extras()[9]
            for i in range(3):
                a = self.t * 5 + i*math.tau/3
                s.blit(bolt, bolt.get_rect(center=(bx+36*math.cos(a), by+30*math.sin(a))))

    def _draw_ground_life(self, s: pygame.Surface) -> None:
        for x, t, kind in self.splats:
            frame = self.sprites.shell[min(2, int(t * 8))]
            if kind is EggKind.ROTTEN:
                frame = frame.copy()
                frame.fill((150, 210, 90), special_flags=pygame.BLEND_RGB_MULT)
            s.blit(frame, (int(x) - frame.get_width() // 2, GROUND_Y - frame.get_height() + 4))
        for x, y, vx, t in self.chicks:
            img = self.sprites.chick[int(t * 10) % 2]
            if vx < 0:
                img = pygame.transform.flip(img, True, False)
            s.blit(img, img.get_rect(midbottom=(x, y+18-round(5*abs(math.sin(t*10))))))
        if self.hare_show > 0.0:
            running = abs(self.hare_target - self.hare_show) > 1e-3
            if running:
                img = self.sprites.hare[2 if int(self.t * 10) % 2 else 0]
            else:
                img = self.sprites.hare[1 if math.sin(self.t * 4) > 0.7 else 0]
            if running and self.hare_target < self.hare_show:
                img = pygame.transform.flip(img, True, False)  # убегает обратно влево
            r = self.hare_rect(self.hare_show)
            lift = round(abs(math.sin(self.t * 13)) * 12) if running else 0
            s.blit(img, (r.x, r.bottom - img.get_height() - lift))
