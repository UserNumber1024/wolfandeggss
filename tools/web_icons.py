"""Render the victory portrait at build time for browser and home-screen icons."""
import json

import pygame as pg

from wolfeggs.gfx.finale import portrait

TITLE = "Волк в курятнике — Четыре сезона"
SHORT = "Волк в курятнике"
THEME = "#172644"
ICONS = (("favicon.png", 32), ("apple-touch-icon.png", 180),
         ("icon-192.png", 192), ("icon-512.png", 512), ("maskable-512.png", 512))


def badge(maskable=False):
    # Draw directly from the game's procedural front-facing head.
    size = 112 if maskable else 84
    c = size // 2
    canvas = pg.Surface((size, size))
    canvas.fill(THEME)
    for r, color in ((c-2, "#f29b31"), (c-4, "#ffe48a"), (c-6, "#104077"),
                     (c-8, "#2378b5"), (c-12, "#45bce1")):
        pg.draw.circle(canvas, color, (c, c), r)
    head = portrait(pg.Surface((166, 146), pg.SRCALPHA), 1, False, True)
    canvas.blit(head, (c-65, c-34))
    return canvas


def render(directory):
    normal, masked = badge(), badge(True)
    for filename, size in ICONS:
        src = masked if filename.startswith("maskable") else normal
        image = pg.transform.scale(src, (size, size)) if size >= 180 else pg.transform.smoothscale(src, (size, size))
        pg.image.save(image, str(directory / filename))
    manifest = {
        "name": TITLE, "short_name": SHORT, "lang": "ru",
        "start_url": "./", "scope": "./", "display": "standalone",
        "theme_color": THEME, "background_color": THEME,
        "icons": [
            {"src": name, "sizes": f"{size}x{size}", "type": "image/png",
             "purpose": "maskable" if name.startswith("maskable") else "any"}
            for name, size in ICONS if size >= 192
        ],
    }
    (directory / "site.webmanifest").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def links():
    return f"""<link rel="icon" type="image/png" sizes="32x32" href="favicon.png?v=wolf">
    <link rel="apple-touch-icon" sizes="180x180" href="apple-touch-icon.png">
    <link rel="manifest" href="site.webmanifest">
    <meta name="apple-mobile-web-app-title" content="{SHORT}">
    <meta name="theme-color" content="{THEME}">"""
