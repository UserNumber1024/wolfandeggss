"""Интерфейс и анимации четвёрки сезонов."""
import math
from functools import lru_cache

import numpy as np

import pygame as pg

from .. import balance as B
from ..logic.types import EggKind as K, MODES, Pos, Side
from .layout import basket_point, chute_point
from .sprites import rim
from .atlas import actors, bosses, hats, kit, extras
from .trim import panel, divider
from .texts import MODE_NAMES

INK = (25, 21, 43)
GOLD = (255, 215, 101)
WHITE = (244, 246, 255)
MINT = (103, 241, 183)
BLUE = (126, 201, 255)

GUIDE = {
    K.HEART: "СЕРДЦЕ   +1 ЖИЗНЬ",
    K.CLOCK: "ЧАСЫ   ЗАМЕДЛЯЮТ ВРЕМЯ",
    K.MAGNET: "МАГНИТ   ЛОВИТ НА СОСЕДНЕМ ЯРУСЕ",
    K.SILENCE: "ТИШИНА   ЗАКРЫВАЕТ КУРЯТНИК",
    K.TWIN: "ДВОЙНИК   КОРЗИНА НА МЕСТЕ ЛОВЛИ",
    K.STEEL: "СТАЛЬ   ЗАЩИТА ОТ БОМБ И ГНИЛИ",
    K.MIRROR: "ЗЕРКАЛО   ЛОВИТ С ОБЕИХ СТОРОН",
    K.NET: "СЕТКА   СПАСАЕТ ТРИ ЯЙЦА",
    K.FEATHER: "ПЕРО   НОВЫЕ ЯЙЦА ПАДАЮТ МЕДЛЕННО",
    K.GILT: "ПОЗОЛОТА   ОБЫЧНЫЕ СТАНУТ ЗОЛОТЫМИ",
    K.GOLDEN: "ЗОЛОТОЕ   5 ОЧКОВ",
    K.COSTUME: "КОСТЮМ   ОТКРЫВАЕТ НАРЯД",
    K.CHICK: "ЦЫПЛЁНОК   ПРЫГАЕТ НА СОСЕДНИЙ ЯРУС",
    K.SPLIT: "ДВОЙНОЕ   ДВА ЯЙЦА ПОДРЯД",
    K.ICE: "ЛЕДЯНОЕ   НАБИРАЕТ СКОРОСТЬ",
    K.RETURN: "БУМЕРАНГ   ВЫЙДЕТ ИЗ ДРУГОЙ ДВЕРИ",
    K.GHOST: "ПРИЗРАК   ЛОВИ КАК ОБЫЧНОЕ",
    K.CROW: "ВОРОН   ПЕРЕНЕСЁТ НА ДРУГОЙ ЖЁЛОБ",
    K.FROST: "ИНЕЙ   ЗАМИРАЕТ И СНОВА КАТИТСЯ",
    K.ROTTEN: "ТУХЛОЕ   ПРОПУСТИ ИЛИ ПОТЕРЯЕШЬ ЖИЗНЬ",
    K.BOMB: "БОМБА   СЖИГАЕТ БОНУСЫ И СЕРИЮ",
}


def center(s, font, text, y, color=WHITE, x=640):
    img = font.render(text, color, INK)
    s.blit(img, (x - img.get_width() // 2, y))


def pause(s, app, g):
    s.blit(panel(1232, 696, True), (24, 12))
    divider(s, 100, 72, 1080)
    divider(s, 100, 548, 1080)
    center(s, app.font2, "ПАУЗА   " + MODE_NAMES[MODES.index(g.mode)], 36, GOLD)
    if g.classic:
        center(s, app.font2, "4 ЖЁЛОБА   3 ЖИЗНИ", 248)
        center(s, app.font, "ЛОВИ КАЖДОЕ ЯЙЦО   1 ЯЙЦО = 1 ОЧКО", 310)
    else:
        center(s, app.font, "БОНУСЫ", 86, MINT, 330)
        center(s, app.font, "НАГРАДЫ   /   ОСОБЫЕ   /   ОПАСНЫЕ", 86, BLUE, 940)
        for i, (k, line) in enumerate(GUIDE.items()):
            x, y = (64 if i < 10 else 660), 130 + (i if i < 10 else i - 10) * 40
            if g.hardcore and k is K.HEART:
                continue
            s.blit(pg.transform.smoothscale(app.sprites.egg[k], (30, 36)), (x, y - 18))
            seconds = B.TIMED.get(k.value, B.TWIN_TIME if k is K.TWIN else 0)
            if seconds:
                line += f"  {seconds:g} С"
            s.blit(app.font.render(line, rim(k), INK), (x + 50, y - 8))
        note = "ОДНА ЖИЗНЬ" if g.hardcore else f"ОМЛЕТ   {B.OMELET_COUNT} ОБЫЧНЫХ ЯИЦ = +1 ЖИЗНЬ"
        center(s, app.font, "ИДЕАЛЬНАЯ ЛОВЛЯ   ×2     /     " + note, 564, GOLD)
    center(s, app.font, "ПРОБЕЛ   ПРОДОЛЖИТЬ", 678, BLUE)


@lru_cache(maxsize=256)
def dress(img, suit, side, steel=False):
    """Варианты кадра кэшируются. Покрытие корзины движется вместе с лапами."""
    if not suit and not steel:
        return img
    result = img.copy()
    if side is Side.LEFT:
        result = pg.transform.flip(result, True, False)
    if steel:
        pixels = pg.surfarray.pixels3d(result)
        wicker = pixels[-64:, 40:-20]
        gold = wicker[:, :, 0].astype(int) - wicker[:, :, 2] > 28
        # Накладываем клёпаную сталь только на плетение, сохраняя лапы и контур.
        xs, ys = np.nonzero(gold)
        steel = kit()[2].subsurface(0, 17, 62, 37)
        if xs.size:
            # К краям донышко сужается. Берём текстуру внутри его обводки.
            v = 4 + (ys-ys.min())*28 // max(1, int(np.ptp(ys)))
            inset = 6 + np.maximum(v-14, 0)//3
            u = inset + (xs-xs.min())*(61-2*inset) // max(1, int(np.ptp(xs)))
            wicker[gold] = pg.surfarray.array3d(steel)[u, v]
        del wicker, pixels
    if suit:
        result = _costume(result, suit)
    return pg.transform.flip(result, True, False) if side is Side.LEFT else result


# Точка привязки (центр по X, нижний край по Y) и угол в градусах.
# Столбцы: покой/моргание, прыжок, ловля, радость, промах.
_POSE = {(166, 146): 0, (178, 134): 1, (162, 130): 2, (164, 146): 3, (162, 136): 4}
_FIT = {
    1: ((63, 36, 0), (80, 36, 2), (63, 39, -4), (61, 38, 6), (76, 35, -8)),
    2: ((63, 36, 8), (80, 36, 9), (63, 36, 4), (61, 38, 13), (75, 28, -4)),
    3: ((62, 44, 0), (79, 44, 1), (63, 46, -3), (61, 46, 5), (74, 42, -7)),
    4: ((65, 43, 0), (82, 43, 1), (65, 45, -3), (63, 45, 5), (74, 40, -6)),
    5: ((60, 38, 10), (77, 38, 11), (61, 35, 7), (58, 40, 16), (74, 29, -3)),
    6: ((63, 43, 7), (80, 44, 9), (64, 43, 5), (60, 45, 14), (71, 34, -6)),
    7: ((61, 38, 7), (78, 38, 8), (62, 38, 4), (59, 40, 13), (74, 31, -4)),
    8: ((62, 37, 12), (79, 37, 13), (62, 37, 8), (60, 39, 18), (75, 29, 0)),
    9: ((62, 34, 10), (79, 34, 11), (62, 35, 7), (60, 37, 16), (75, 28, -2)),
}


def _headwear(dressed, suit):
    hat = hats()[suit - 1]
    cx, brim, tilt = _FIT[suit][_POSE[dressed.get_size()]]
    # Сначала отделяем ближнюю часть в координатах исходного спрайта.
    front = hat
    if suit in (3, 4, 6):
        front = hat.copy()
        if suit == 3:
            opening = [(36, 44), (39, 38), (45, 34), (54, 31), (65, 29), (73, 29)]
            pg.draw.polygon(front, (0, 0, 0, 0), opening + [(84, 26), (84, 58), (36, 58)])
            pg.draw.lines(front, (58, 25, 30), False, opening, 2)
        elif suit == 4:
            front.fill((0, 0, 0, 0), (40, 34, 38, 21))
        else:
            # Дальняя дужка заячьего ободка проходит за лбом.
            front.fill((0, 0, 0, 0), (40, 44, 20, 24))
    overlay = pg.transform.rotate(front, tilt)
    pad = overlay.get_height() - brim
    result = pg.Surface((dressed.get_width(), dressed.get_height()+pad), pg.SRCALPHA)
    rect = overlay.get_rect(midtop=(cx, 0))
    if front is not hat:
        result.blit(pg.transform.rotate(hat, tilt), rect)
    result.blit(dressed, (0, pad))
    result.blit(overlay, rect)
    return result


def _costume(dressed, suit):
    color = (WHITE, GOLD, WHITE, (232, 99, 52), (122, 82, 61), WHITE,
             (255, 183, 197), (63, 54, 104), BLUE, GOLD)[suit]
    rgb = pg.surfarray.pixels3d(dressed)
    shirt = rgb[36:-58, 44:-38]
    mask = shirt[:, :, 2].astype(int) - shirt[:, :, 0] > 65
    shirt[mask] = (shirt[mask, 2:3].astype(float) * np.array(color) / 255).astype(np.uint8)
    del shirt, rgb
    return _headwear(dressed, suit)


def raven(t, left=False):
    frame = bosses()[7 + int(t * 9) % 2]
    return pg.transform.flip(frame, True, False) if left else frame


def sparkle(s, x, y, t, gold=False):
    size = 8 + round(5 * (1 + math.sin(10*t)))
    img = pg.transform.scale(kit()[9 if gold else 10], (size, size))
    s.blit(img, img.get_rect(center=(round(x), round(y))))


@lru_cache(maxsize=32)
def _ghost_wake(frame, right):
    """16 фаз пиксельного шлейфа, отражённые для второго ската."""
    if right:
        return pg.transform.flip(_ghost_wake(frame, False), True, False)
    wake = pg.Surface((120, 64), pg.SRCALPHA)
    phase = frame * math.tau / 16
    for radius, alpha in ((25, 30), (22, 56), (19, 92)):
        pg.draw.circle(wake, (117, 244, 255, alpha), (60, 32), radius)
    for i in range(24, 4, -1):
        x = 60 - 2*i
        y = 30 - 2*round(i/5 + 2*math.sin(phase - i*.36))
        h = 2*(1 + (24-i)//4)
        pg.draw.rect(wake, (102, 91, 222, 184-5*i), (x, y-h, 2, 2*h))
        pg.draw.rect(wake, (150, 252, 255, 232-6*i), (x, y-h//2, 2, h))
    for j in range(3):
        age = (frame + 5*j) % 16
        x, y = 42 - age*2, 25 + j*7 - age
        r = 3 if age < 9 else 1
        color = (215, 255, 255, 255-14*age)
        pg.draw.rect(wake, color, (x-r, y-1, r*2, 2))
        pg.draw.rect(wake, color, (x-1, y-r, 2, r*2))
    return wake


def ghost_effect(s, x, y, egg, now, progress):
    # У края жёлоба яйцо возвращается на обычную высоту ловли.
    phase = (now - egg.lay_time) * 1.5
    strength = max(0., min(1., progress * 10, (1-progress) * 8))
    lift = round(strength * (5 + 3*math.sin(phase * math.tau)))
    if strength:
        wake = _ghost_wake(int(phase * 16) % 16, egg.chute.side is Side.RIGHT)
        if strength < 1:
            wake = wake.copy()
            wake.set_alpha(round(255*strength))
        s.blit(wake, wake.get_rect(center=(round(x), round(y)-lift)))
    return lift


SPIRIT_TIME = 1.65


@lru_cache(maxsize=32)
def _spirit_frame(frame, wink):
    """Пиксельный призрак машет лапками, нижний край колышется."""
    img = pg.Surface((32, 32), pg.SRCALPHA)
    phase = frame * math.tau / 16
    ink, edge, light = (54, 39, 101), (125, 112, 218), (136, 239, 255)
    white = (237, 255, 255)
    # Силуэт с волнистой кромкой и подсветкой снизу.
    for x in range(5, 27):
        top = 14 - round(math.sqrt(121 - (x - 15.5)**2))
        end = 26 + round(1.7 * math.sin(.83*x + phase))
        pg.draw.line(img, ink, (x, top), (x, end))
        if x not in (5, 26):
            pg.draw.line(img, edge, (x, top+1), (x, end-1))
            if x not in (6, 25):
                pg.draw.line(img, light, (x, top+1), (x, end-3))
                pg.draw.line(img, white, (x, top+2), (x, end-6))
    for sign in (-1, 1):
        cx = 15 + (5 if sign > 0 else -4)
        hand = (16 + sign*12, 17 + round(2*sign*math.sin(phase)))
        pg.draw.circle(img, ink, hand, 4)
        pg.draw.circle(img, light, hand, 3)
        pg.draw.circle(img, white, (hand[0], hand[1]-1), 2)
        if wink and sign > 0:
            pg.draw.lines(img, ink, False, [(cx-2,14),(cx,12),(cx+2,14)], 2)
        else:
            pg.draw.ellipse(img, ink, (cx-2, 10, 4, 6))
            img.set_at((cx-1, 11), white)
        pg.draw.rect(img, (255, 152, 192), (cx-2, 16, 4, 2))
    pg.draw.lines(img, ink, False, [(13,17),(15,19),(16,19),(18,17)], 2)
    return pg.transform.scale(img, (96, 96))


def draw_spirit(s, x, y, age):
    # Уходит от корзины в сторону своего ската, за игровыми объектами.
    t = age / SPIRIT_TIME
    direction = -1 if x < s.get_width() / 2 else 1
    x += direction * (185 * (1-(1-t)**2) + 10*math.sin(t*math.tau))
    # Зависает в просвете над тем жёлобом, с которого скатилось яйцо.
    rise = 170 if y > 610 else 120
    y -= rise * (1-(1-min(1., t*1.65))**3) + 5*math.sin(t*math.tau*2)
    strength = min(1., t*5, (1-t)*3)
    img = _spirit_frame(int(age * 20) % 16, .63 < age < .83)
    if t < .2:
        img = pg.transform.scale_by(img, .4 + 3*t)
    else:
        img = img.copy()
    img.set_alpha(round(235*strength))
    s.blit(img, img.get_rect(center=(round(x), round(y))))
    for i in range(5):
        phase = i*math.tau/5 + age*2
        radius = (48 + 28*t)*strength
        if strength > .3:
            sparkle(s, x+radius*math.cos(phase), y+radius*.65*math.sin(phase), phase)


def route(s, sprites, egg, now, p):
    end = egg.chute
    start = egg.origin or end
    if egg.split_at is not None:
        p = B.SPLIT_POINT + (1 - B.SPLIT_POINT) * (now - egg.split_at) / (egg.arrival - egg.feather - egg.split_at)
        p = min(1., p)
    if egg.kind is K.ICE:
        p = p ** 2
    if egg.kind is K.FROST:
        if .34 <= p < .66:
            fx, fy = chute_point(end, .34)
            ice = extras()[8]
            s.blit(ice, ice.get_rect(center=(fx, fy-20)))
            sparkle(s, fx+22, fy-36, now)
        p = min(p, .34) + max(0, p - .66) * .66 / .34
    if egg.kind is K.RETURN:
        if p < .48:
            end = start
            p = min(p, .48 - p) * 2.4
        else:
            p = (p - .48) / .52
        if .25 < egg.progress(now) < .55:
            x, y = chute_point(egg.chute, 0)
            for i in range(5):
                a = now*6 + i*math.tau/5
                sparkle(s, x+25*math.cos(a), y-18+25*math.sin(a), a, True)
        x, y = chute_point(end, p)
    elif egg.origin:
        a, b = chute_point(start, p), chute_point(end, p)
        t = min(1., max(0., (p - .27) / .32))
        x = a[0] + (b[0] - a[0]) * t
        y = a[1] + (b[1] - a[1]) * t - math.sin(t * math.pi) * 42
        if 0 < t < 1:
            if egg.kind is K.CHICK:
                frame = sprites.chick[int(now * 10) % 2]
                if end.side is Side.RIGHT:
                    frame = pg.transform.flip(frame, True, False)
            else:
                frame = raven(now, end.side is Side.LEFT)
            s.blit(frame, (int(x) - frame.get_width() // 2, int(y) - 36 - frame.get_height()))
    else:
        x, y = chute_point(end, p)
    if egg.feather and p >= 1:
        y += 28 * (1 - (egg.arrival - now) / egg.feather)
    # Угол зависит от пути по жёлобу. При заморозке вращение тоже замирает.
    return x, y, -end.side.value * p


@lru_cache(maxsize=24)
def _helper_frame(mirror, width):
    """Cache the pixel outlines so the browser only blits them during play."""
    if mirror:
        # Отражаем открытую половину корзины, вторая скрыта лапой волка.
        half = actors()[0]["idle"][0].subsurface((134, 62, 32, 43))
        img = pg.Surface((64, 43), pg.SRCALPHA)
        img.blit(pg.transform.flip(half, True, False), (0, 0))
        img.blit(half, (32, 0))
    else:
        src = kit()[0]
        img = pg.transform.scale(src, (width, round(width * src.get_height() / src.get_width())))
    silhouette = pg.mask.from_surface(img)
    frame = pg.Surface((width + 10, img.get_height() + 10), pg.SRCALPHA)
    for radius, color in ((4, (17, 44, 91)), (3, (87, 206, 255) if mirror else MINT),
                          (1, (218, 253, 255))):
        stamp = silhouette.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
        for i in range(8):
            a = i * math.pi / 4
            frame.blit(stamp, (5 + round(radius * math.cos(a)), 5 + round(radius * math.sin(a))))
    frame.blit(img, (5, 5))
    return frame


def _helper_alpha(remaining):
    if remaining >= 2:
        return 255
    return 190 + round(65 * math.cos(2 * math.tau * remaining))


def basket(s, pos, t, remaining, mirror=False):
    x, y = basket_point(pos)
    if mirror:
        width = 64
    else:
        pulse = math.sin(math.tau * (B.TWIN_TIME - remaining))
        width = 76 + round((8 + 6 * pulse) * min(1, remaining / 2))
    img = _helper_frame(mirror, width)
    if remaining < 2:
        img = img.copy()
        img.set_alpha(_helper_alpha(remaining))
    if mirror:
        s.blit(img, img.get_rect(center=(x, y-3)))
        # Звёздочка бежит по овальному ободку.
        sparkle(s, x + 26*math.cos(3*t), y-12 + 6*math.sin(3*t), t)
    else:
        s.blit(img, img.get_rect(center=(x, y-6)))
        sparkle(s, x + round(width * .36 * math.sin(3*t)), y-16, t, gold=True)


def helpers(s, g, font, t):
    for pos, end in g.twins.items():
        x, y = basket_point(pos)
        remaining = end - g.real_time
        secs = math.ceil(remaining)
        if pos != g.wolf:
            basket(s, pos, t, remaining)
        cx = x + pos.side.value * 51
        s.blit(panel(40, 34), (cx-20, y-6))
        center(s, font, str(secs), y + 9 - 3*font.scale, MINT if secs > 2 else GOLD, cx)
    if g.effects.active(K.MIRROR):
        other = Pos(Side(-g.wolf.side.value), g.wolf.row)
        left = g.effects.remaining(K.MIRROR)
        if other not in g.twins:
            basket(s, other, t, left, True)
        else:
            # One basket at a shared position. The blue glint tracks the mirror.
            x, y = basket_point(other)
            sparkle(s, x - other.side.value * 38, y-24, t)
    for i in range(g.net):
        x = 640 + (2*i-g.net+1)*52
        s.blit(kit()[3], (x-54, 630 + round(2*math.sin(t*5+i))))


def status(s, g, font, sprites, t, pose=0, timer_font=None):
    if not g.classic and not g.hardcore:
        s.blit(extras()[4], (930, 3))
        center(s, font, f"{g.omelet}/{B.OMELET_COUNT}", 12, WHITE, 1020)
    for i, (kind, seconds) in enumerate(g.effects.timers.items()):
        x = 158 + (i % 4) * (83 if timer_font else 78)
        y = 44 + (i // 4) * 48
        s.blit(panel(81 if timer_font else 76, 46), (x, y))
        s.blit(sprites.egg[kind], (x+6, y+1))
        center(s, timer_font or font, str(math.ceil(seconds)), y+(12 if timer_font else 16),
               WHITE if seconds > 3 else GOLD, x+(59 if timer_font else 54))
    if g.boss:
        img = bosses()[3*(g.boss-1) + pose]
        if g.boss == 3 and pose:
            img = raven(t)
        s.blit(panel(294, 52), (493, 42))
        carrying = g.boss == 3 and any(
            e.origin and .27 < e.progress(g.world_time) < .59 and e.kind not in (K.CHICK, K.RETURN)
            for e in g.eggs)
        if not carrying:
            s.blit(img, img.get_rect(midbottom=(829, 113 + int(3*math.sin(t*5)))))
        center(s, font, B.BOSS_NAMES[g.boss-1], 52, GOLD)
        for i in range(B.BOSS_HITS):
            x = 511 + i*13
            s.fill("#fc655c" if i < g.hp else "#0a1429", (x, 74, 11, 10))
            if i < g.hp:
                s.fill("#ffbea4", (x, 74, 11, 3))
    if g.notice_until > g.real_time:
        center(s, font, g.notice, 686, GOLD)
