"""После последней ловли волк поворачивается к зрителю и встречает салют."""
import math
import random

import pygame as pg

from . import arcade
from .layout import BASKET_DX, W, H, wolf_anchor
from ..logic.types import EggKind, Side

CATCH = .34
DURATION = 7.6
GOLD = (255, 195, 59)
PINK = (255, 86, 145)
ICE = (65, 216, 255)
MINT = (92, 255, 164)
# Время раскрытия, центр в координатах экрана, радиус, цвет.
SALUTE = (
    (3.35, 302, 209, 157, GOLD), (3.68, 981, 238, 170, ICE),
    (4.24, 164, 330, 112, PINK), (4.52, 813, 130, 102, MINT),
    (4.92, 446, 151, 110, ICE), (5.26, 1076, 307, 135, PINK),
    (5.75, 265, 248, 188, MINT), (5.94, 976, 224, 185, GOLD),
    (6.22, 630, 137, 148, PINK),
)


def ease(t):
    t = min(1., max(0., t))
    return t*t*(3-2*t)


def portrait(base, turn, blink, smile):
    """Поворот головы на неподвижных плечах. Поворот задан от профиля до анфаса."""
    img = base.copy()
    img.fill((0, 0, 0, 0), (0, 0, 166, 64))
    ink, shadow, fur = (29, 21, 37), (93, 79, 102), (145, 135, 155)
    cream, white = (246, 235, 228), (255, 253, 244)
    angle = (1-turn)*math.pi/2
    side, front = math.sin(angle), math.cos(angle)
    cx = 65 + round(7*side)
    snout = cx + round(16*side)
    nose = cx + round(48*side)
    ny = 34 + round(10*front)
    # Уши расходятся в стороны. Дальнее ухо выходит из-за лба.
    for sign in (-1, 1):
        x = cx + sign*round(10+9*front) - round(11*side)
        tip = x+sign*round(5+3*front)
        points = [(x-11, 25), (tip-3, 3), (tip+2, 1), (x+12, 21)]
        pg.draw.polygon(img, shadow, points)
        pg.draw.polygon(img, (247, 147, 147), [(tip, 7), (x-7, 23), (x+7, 22)])
        pg.draw.lines(img, ink, True, points, 3)
    # Скулы, шерсть и подбородок.
    left, right = cx-27, cx+27
    face = [(left+2, 33), (left+6, 23), (cx-12, 16), (cx+6, 14),
            (right-6, 20), (right+1, 32), (right+6, 41), (right+1, 41),
            (right+7, 48), (right, 48), (right+2, 54), (cx+12, 60),
            (cx, 67), (cx-9, 62), (left, 60), (left+3, 56),
            (left-6, 53), (left, 48), (left-8, 44)]
    pg.draw.polygon(img, shadow, face)
    pg.draw.ellipse(img, fur, (cx-24, 16, 50, 42))
    pg.draw.polygon(img, fur, [(cx, 38), (left-4, 44), (left+8, 45),
                                (left, 52), (cx, 55), (right+3, 46), (right-5, 38)])
    pg.draw.lines(img, ink, True, face, 3)
    chin = snout + round(7*side)
    pg.draw.ellipse(img, ink, (chin-20, 43, 41, 20))
    pg.draw.ellipse(img, cream, (chin-19, 42, 37, 18))
    pg.draw.ellipse(img, cream, (snout-21, 40, 37, 17))
    # Сначала в камеру переводится взгляд, затем доворачивается мордочка.
    for sign in (1, -1):
        width = 13 if sign == -1 else round(13*front)
        if width < 4:
            continue
        eye = snout + sign*round(9*front)
        y = 31 + round(2*front)
        if blink:
            pg.draw.lines(img, ink, False, [(eye-5,y+1),(eye,y-1),(eye+5,y+1)], 3)
        else:
            pg.draw.ellipse(img, ink, (eye-width//2-1, y-8, width+2, 18))
            pg.draw.ellipse(img, white, (eye-width//2, y-7, width, 16))
            pupil = eye - sign*2 - round(2*side)
            pg.draw.ellipse(img, ink, (pupil-3, y-4, 7, 12))
            pg.draw.rect(img, white, (pupil-1, y-3, 2, 3))
        by = y - 10 - (2 if sign == -1 and not smile else 0)
        pg.draw.lines(img, ink, False, [(eye-5,by+1),(eye,by-2),(eye+5,by)], 2)
    if smile:
        pg.draw.ellipse(img, ink, (chin-10, 46, 21, 12))
        pg.draw.ellipse(img, (229, 83, 87), (chin-6, 52, 13, 5))
    else:
        pg.draw.lines(img, ink, False, [(chin-8,51),(chin,54),(chin+8,51)], 2)
    # Верхняя часть морды укорачивается в перспективе.
    muzzle = [(snout-11, 44), (nose-3, ny), (nose+5, ny+3),
              (nose+1, ny+10), (snout+8, 51), (snout-9, 49)]
    pg.draw.polygon(img, cream, muzzle)
    pg.draw.lines(img, ink, False, muzzle[1:5], 2)
    for sign in (-1, 1):
        pg.draw.ellipse(img, cream, (snout+sign*8-9, 41, 18, 11))
        for dx, dy in ((10, 46), (13, 48), (9, 49)):
            img.set_at((snout+sign*dx, dy), shadow)
    pg.draw.ellipse(img, (19, 15, 25), (nose-7, ny-5, 14, 10))
    pg.draw.rect(img, (197, 184, 197), (nose-4, ny-3, 5, 2))
    return img


def shell(surface, t, x, y, radius, color):
    """След ракеты, вспышка и два кольца искр с сопротивлением и гравитацией."""
    if not -.48 < t < 1.36:
        return
    if t < 0:
        tail = round(y + (H-y)*(t/.48)**2)
        for i in range(10):
            pg.draw.rect(surface, (255, 245-15*i, 165-15*i), (x-2+i%3, tail+i*6, 4-i//3, 4))
        return
    if t < .13:
        pg.draw.circle(surface, (255, 253, 211), (x, y), round(21*(1-t/.13)))
    paths = [(1-math.exp(-3.8*age), 87*age*age)
             for age in (max(0., t-d) for d in (.16, .075, 0.))]
    for i in range(54):
        a = i*math.tau/54 + x
        size = radius*(.50 if i%3 == 0 else .92) * (1 + .11*math.sin(37*i))
        life = 1.12 + .23*math.sin(i*17)
        if t >= life-.04:
            continue
        dx, dy = math.cos(a)*size, math.sin(a)*size
        fade = min(1., (life-t)*2.5)
        tail, mid, tip = [(round(x+dx*r), round(y+dy*r+drop)) for r, drop in paths]
        rgb = tuple(round(v*fade) for v in color)
        pg.draw.line(surface, tuple(v//2 for v in rgb), tail, mid, 2)
        pg.draw.line(surface, rgb, mid, tip, 3)
        pg.draw.circle(surface, rgb, tip, round(4*fade))
        if fade > .45 and (t < .45 or math.sin(42*t+i) > .3):
            pg.draw.rect(surface, (255, 250, 208), (tip[0]-2, tip[1]-2, 4, 4))


class Finale:
    def __init__(self):
        self.time = 0.
        self.frames = {}
        self.back = None
        self.last_frame = None

    def update(self, dt, sfx):
        prev = self.time
        self.time = min(DURATION, prev + dt)
        for start, *_ in SALUTE:
            if prev < start <= self.time:
                sfx.play("firework")

    def draw(self, surface, renderer, game):
        if self.last_frame is not None:
            surface.blit(self.last_frame, (0, 0))
            return
        t = self.time
        x, feet = wolf_anchor(game.wolf)
        side = game.wolf.side
        if self.back is None:
            self.back = pg.Surface((W, H))
            renderer.bg.draw_back(self.back)
            renderer._draw_rig(self.back, game)
            self.night = self.back.copy()
            self.night.fill((46, 54, 108), special_flags=pg.BLEND_RGB_MULT)
            rng = random.Random(37)
            for _ in range(170):
                pg.draw.rect(self.night, (160, 185, 231), (rng.randrange(W), rng.randrange(H), 2, 2))
        zoom = 1 + ease((t-CATCH)/1.44)*1.8 - ease((t-2.37)/1.08)*.96
        camera = pg.Rect(0, 0, round(W/zoom), round(H/zoom))
        camera.center = (x, feet-87)
        camera.clamp_ip(self.back.get_rect())
        night = ease((t-2.25)/.87)
        backdrop = (self.night if night >= 1 else self.back).subsurface(camera)
        if 0 < night < 1:
            sky = self.night.subsurface(camera)
            sky.set_alpha(round(255*night))
            # Смешиваем до увеличения, только на время сумерек.
            backdrop = backdrop.copy()
            backdrop.blit(sky, (0, 0))
        pg.transform.scale(backdrop, (W, H), surface)
        for start, *params in SALUTE:
            shell(surface, t-start, *params)
        step = round(20*ease((t-.75)/1.48))
        blink = .69 < t < .82 or 2.50 < t < 2.62 or 5.14 < t < 5.24
        smile = t >= 2.58
        key = (step, blink, smile)
        if key not in self.frames:
            idle = renderer.sprites.wolf["idle"][int(blink)]
            frame = portrait(idle, step/20, blink, smile) if step else idle
            frame = arcade.dress(frame, game.suit, Side.RIGHT, game.effects.active(EggKind.STEEL))
            self.frames[key] = pg.transform.flip(frame, True, False) if side is Side.LEFT else frame
        frame = self.frames[key]
        anchor = 30 + BASKET_DX
        body = frame.get_width()-anchor if side is Side.RIGHT else anchor
        bob = round(2*math.sin(4*t))
        pos = (round((x-body-camera.x)*zoom), round((feet-frame.get_height()+bob-camera.y)*zoom))
        surface.blit(pg.transform.scale_by(frame, zoom), pos)
        if t >= DURATION:
            self.last_frame = surface.copy()
            self.back = self.night = None
            self.frames.clear()
