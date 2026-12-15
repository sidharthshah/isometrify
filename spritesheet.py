"""Procedural spritesheet for ISOMETRIFY.

The whole atlas is drawn in code at boot, then exported for inspection:

    assets/spritesheet.png            raw 12 x 8 atlas (64px cells, alpha)
    assets/spritesheet.json           frame rects, anchors, animation groups
    assets/spritesheet_annotated.png  labelled designer sheet with anchor marks

Conventions
-----------
* Every sprite lives in a 64x64 cell -> 12 columns, 8 rows (768 x 512).
* Terrain tiles draw a 64x32 diamond whose centre is the cell point (32, 48).
* Upright sprites (props, player, slimes, buildings) put their "feet" /
  ground-contact point on that same (32, 48) anchor.
* Centred sprites (projectiles, icons, effects) use (32, 32).
That single rule means the renderer only ever needs
    blit(sprite, screen_pos - anchor)
to place anything in the world or the HUD.
"""

from __future__ import annotations

import json
import math
import os
import random

import pygame

from settings import CELL, SHEET_COLS, SHEET_ROWS, ENEMY_DEFS, SLIME_COLORS

SS = 2  # supersampling factor -> smooth anti-aliased shapes at 64px

HERE = os.path.dirname(os.path.abspath(__file__))
KENNEY_DIR = os.path.join(HERE, "assets", "kenney")

# Kenney CC0 assets used for HUD icons and FX cells (see assets/kenney/LICENSES.md).
# If the files are missing, the procedural drawings below are used instead.
KENNEY_ICON_CELLS = {
    "icon_crystal": ("bgi_suit_diamonds.png", (120, 234, 250), 40),
    "icon_spire": ("bgi_structure_watchtower.png", (255, 196, 96), 40),
    "icon_mortar": ("bgi_exploding.png", (255, 136, 74), 40),
    "icon_repair": ("bgi_suit_hearts.png", (255, 116, 128), 40),
    "icon_flame": ("bgi_campfire.png", (255, 176, 76), 42),
    "icon_skull": ("bgi_skull.png", (234, 230, 214), 42),
    "icon_coin": ("bgi_dollar.png", (250, 208, 78), 38),
    "icon_upgrade": ("gi_arrowUp.png", (118, 226, 138), 40),
}
_KENNEY_IMG = {}
_KENNEY_PART = {}
_KENNEY_CELL = {}


def _load_kenney(rel):
    img = _KENNEY_IMG.get(rel)
    if img is not None:
        return img
    path = os.path.join(KENNEY_DIR, rel)
    if not os.path.exists(path):
        return None
    img = pygame.image.load(path)
    if pygame.display.get_surface() is not None:
        img = img.convert_alpha()
    _KENNEY_IMG[rel] = img
    return img


def _crop_alpha(img):
    r = img.get_bounding_rect()
    if r.w > 0 and r.h > 0:
        return img.subsurface(r).copy()
    return img.copy()


def _tint_copy(img, color, alpha=255):
    out = img.copy()
    out.fill((color[0], color[1], color[2], 255), special_flags=pygame.BLEND_RGBA_MULT)
    if alpha < 255:
        out.set_alpha(alpha)
    return out


def _colorize_particle(img, color):
    """Use only the particle's alpha silhouette and fill it with a flat colour."""
    out = img.copy()
    out.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_ADD)
    out.fill((color[0], color[1], color[2], 255), special_flags=pygame.BLEND_RGBA_MULT)
    return out


def _kfit(img, w, h):
    iw, ih = img.get_size()
    k = min(w / iw, h / ih)
    return pygame.transform.smoothscale(img, (max(1, int(round(iw * k))), max(1, int(round(ih * k)))))


def _kput(dst, img, cx, cy, alpha=255, squash=1.0):
    if img is None:
        return
    if squash != 1.0:
        w, h = img.get_size()
        img = pygame.transform.smoothscale(img, (max(1, int(round(w))), max(1, int(round(h * squash)))))
    if alpha < 255:
        img = img.copy()
        img.set_alpha(alpha)
    dst.blit(img, img.get_rect(center=(int(round(cx)), int(round(cy)))))


def _kpart(name, color):
    key = (name, color)
    img = _KENNEY_PART.get(key)
    if img is not None:
        return img
    raw = _load_kenney(os.path.join("particles", name + ".png"))
    if raw is None:
        return None
    img = _colorize_particle(_crop_alpha(raw), color)
    _KENNEY_PART[key] = img
    return img


def _kenney_explosion(frame):
    needed = ("circle_05", "smoke_02", "smoke_03", "smoke_04", "smoke_06", "smoke_08",
              "flare_01", "star_05", "star_07", "fire_01", "fire_02")
    if any(_load_kenney(os.path.join("particles", n + ".png")) is None for n in needed):
        return None
    s = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
    if frame == 0:      # bright flash
        _kput(s, _kfit(_kpart("circle_05", (255, 122, 40)), 46, 46), 32, 36, 150)
        _kput(s, _kfit(_kpart("smoke_02", (255, 160, 70)), 36, 36), 32, 35, 190)
        _kput(s, _kfit(_kpart("flare_01", (255, 250, 224)), 46, 12), 32, 34)
        _kput(s, _kfit(_kpart("star_07", (255, 252, 236)), 42, 42), 32, 34)
    elif frame == 1:    # fireball
        _kput(s, _kfit(_kpart("circle_05", (255, 120, 40)), 58, 58), 32, 34, 150)
        _kput(s, _kfit(_kpart("smoke_04", (255, 136, 48)), 52, 52), 32, 35, 245)
        _kput(s, _kfit(_kpart("smoke_03", (255, 200, 92)), 38, 38), 32, 35, 235)
        _kput(s, _kfit(_kpart("fire_02", (255, 246, 192)), 44, 44), 32, 34, 240)
        _kput(s, _kfit(_kpart("star_05", (255, 252, 230)), 16, 16), 32, 34, 235)
    elif frame == 2:    # rolling fire cloud
        _kput(s, _kfit(_kpart("smoke_06", (232, 108, 44)), 60, 60), 32, 33, 215)
        _kput(s, _kfit(_kpart("smoke_04", (255, 178, 70)), 42, 42), 30, 35, 205)
        _kput(s, _kfit(_kpart("fire_01", (255, 232, 150)), 34, 34), 38, 33, 205)
        for px, py, r in ((20, 26, 5), (45, 24, 4), (48, 44, 5), (17, 44, 4)):
            _kput(s, _kfit(_kpart("star_05", (255, 214, 130)), r * 2, r * 2), px, py, 225)
    else:               # smoke + embers
        _kput(s, _kfit(_kpart("smoke_08", (104, 98, 118)), 60, 60), 32, 32, 180)
        _kput(s, _kfit(_kpart("smoke_06", (128, 118, 136)), 46, 46), 36, 36, 150)
        for px, py, r in ((22, 25, 4), (43, 22, 3), (48, 42, 4), (18, 44, 3)):
            _kput(s, _kfit(_kpart("star_05", (255, 176, 92)), r * 2, r * 2), px, py, 195)
    return s


def _kenney_frost(frame):
    needed = ("circle_05", "magic_02", "magic_03", "magic_05", "star_07")
    if any(_load_kenney(os.path.join("particles", n + ".png")) is None for n in needed):
        return None
    t = (frame + 1) / 4.0
    s = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
    rx = 12 + 19 * t
    a = int(240 * (1 - t * 0.72))
    # ground rings are squashed 2:1 to lie on the isometric ground plane
    _kput(s, _kfit(_kpart("circle_05", (90, 210, 250)), rx * 2.1, rx * 2.1), 32, 32, int(a * 0.62), 0.5)
    _kput(s, _kfit(_kpart("magic_03", (132, 236, 254)), rx * 2, rx * 2), 32, 32, a, 0.5)
    if frame >= 1:
        _kput(s, _kfit(_kpart("magic_02", (220, 251, 255)), rx * 1.5, rx * 1.5), 32, 32, int(a * 0.95), 0.5)
    if frame <= 1:
        _kput(s, _kfit(_kpart("magic_05", (200, 248, 255)), 34 - frame * 8, 34 - frame * 8),
              32, 32, 220 - frame * 70, 0.5)
    for j in range(6):
        ang = j * math.tau / 6 + frame * 0.5 + 0.3
        px = 32 + math.cos(ang) * rx * 0.92
        py = 32 + math.sin(ang) * rx * 0.46
        size = 11 - frame * 1.6
        _kput(s, _kfit(_kpart("star_07", (236, 253, 255)), size, size), px, py, min(255, a + 30))
    return s


def _compose_icon(glyph, color):
    """Tint a white 64x64 glyph, add a soft halo + drop shadow (Kenney icon cell look)."""
    g = glyph.copy()
    g.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_ADD)
    g = _tint_copy(g, color)
    s = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
    dot = _kpart("circle_05", color)
    if dot is not None:                      # soft halo behind the glyph
        glow = _kfit(dot, 56, 56)
        glow.set_alpha(54)
        s.blit(glow, glow.get_rect(center=(32, 32)))
    shadow = _tint_copy(g, (12, 16, 30), 120)
    s.blit(shadow, shadow.get_rect(center=(33, 35)))
    s.blit(g, g.get_rect(center=(32, 33)))
    return s


def _kenney_icon_cell(name):
    fn, color, size = KENNEY_ICON_CELLS[name]
    raw = _load_kenney(os.path.join("icons", fn))
    if raw is None:
        return None
    raw = _crop_alpha(raw)
    iw, ih = raw.get_size()
    k = min(size / iw, size / ih)
    img = pygame.transform.smoothscale(raw, (max(1, int(round(iw * k))), max(1, int(round(ih * k)))))
    glyph = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
    glyph.blit(img, img.get_rect(center=(32, 33)))
    return _compose_icon(glyph, color)


def _kenney_override(name):
    if name in _KENNEY_CELL:
        return _KENNEY_CELL[name]
    cell = None
    if name in KENNEY_ICON_CELLS:
        cell = _kenney_icon_cell(name)
    elif name.startswith("fx_explosion_"):
        cell = _kenney_explosion(int(name[-1]))
    elif name.startswith("fx_frost_"):
        cell = _kenney_frost(int(name[-1]))
    else:
        return None
    _KENNEY_CELL[name] = cell
    return cell


def _glyph_icon_cell(name):
    """HUD icon built from a flat white procedural glyph (pickaxe / frost / fallbacks)."""
    ink = Ink()
    GLYPH_DRAWERS[name](ink)
    return _compose_icon(ink.finish(), GLYPH_ICON_COLORS[name])

# ----------------------------------------------------------------------------
# Palette - flat, bright, outline-free "Kenney-style" art
# ----------------------------------------------------------------------------
WHITE = (255, 255, 255)
INK = (44, 52, 78)

GRASS = (124, 203, 91)
GRASS_B = (113, 193, 84)
FLOWER_COLS = [(255, 255, 255), (255, 220, 92), (255, 140, 162), (156, 190, 255)]
SAND = (243, 215, 154)
PATH = (226, 186, 122)
COBBLE = (198, 190, 174)
STONE = (176, 188, 200)
MOSS = (94, 176, 106)
WATER = (74, 168, 234)
WASTE = (124, 94, 200)

ROCK = (158, 170, 184)

WOOD = (176, 118, 70)
WOOD_D = (140, 90, 52)
WOOD_L = (212, 158, 102)
PACK = (197, 140, 84)
PACK_D = (154, 102, 58)
STRAP = (120, 82, 52)

CYAN = (92, 214, 238)
CYAN_L = (186, 244, 255)
CYAN_D = (48, 158, 196)
GOLD = (255, 200, 74)
GOLD_D = (224, 158, 38)
IRON = (88, 101, 124)
IRON_L = (136, 152, 178)
IRON_D = (62, 72, 94)


def shade(color, k):
    """Lighten (k > 1) or darken (k < 1) a flat colour."""
    r, g, b = color[:3]
    if k >= 1.0:
        t = k - 1.0
        return (int(r + (255 - r) * t), int(g + (255 - g) * t), int(b + (255 - b) * t))
    return (max(0, int(r * k)), max(0, int(g * k)), max(0, int(b * k)))


def _a(color, alpha):
    return (color[0], color[1], color[2], alpha)


# ----------------------------------------------------------------------------
# Tiny supersampled canvas
# ----------------------------------------------------------------------------

class Ink:
    """Draw in logical 64x64 coordinates, rendered at 2x then downsampled."""

    def __init__(self):
        self.s = pygame.Surface((CELL * SS, CELL * SS), pygame.SRCALPHA)

    def _run(self, color, fn):
        if len(color) == 4 and color[3] < 255:
            layer = pygame.Surface(self.s.get_size(), pygame.SRCALPHA)
            fn(layer, color)
            self.s.blit(layer, (0, 0))
        else:
            fn(self.s, color)

    def poly(self, color, pts, width=0):
        p = [(round(x * SS), round(y * SS)) for x, y in pts]
        w = max(1, int(round(width * SS))) if width else 0
        self._run(color, lambda s, c: pygame.draw.polygon(s, c, p, w))

    def ell(self, color, cx, cy, rx, ry, width=0):
        rect = [
            round((cx - rx) * SS),
            round((cy - ry) * SS),
            max(1, round(2 * rx * SS)),
            max(1, round(2 * ry * SS)),
        ]
        w = max(1, int(round(width * SS))) if width else 0
        self._run(color, lambda s, c: pygame.draw.ellipse(s, c, rect, w))

    def circ(self, color, cx, cy, r, width=0):
        self.ell(color, cx, cy, r, r, width)

    def rect(self, color, x, y, w, h, radius=0, width=0):
        rect = [
            round(x * SS),
            round(y * SS),
            max(1, round(w * SS)),
            max(1, round(h * SS)),
        ]
        br = int(round(radius * SS))
        ww = max(1, int(round(width * SS))) if width else 0
        self._run(color, lambda s, c: pygame.draw.rect(s, c, rect, ww, border_radius=br))

    def line(self, color, p1, p2, width=1.0):
        a = (round(p1[0] * SS), round(p1[1] * SS))
        b = (round(p2[0] * SS), round(p2[1] * SS))
        w = max(1, int(round(width * SS)))
        self._run(color, lambda s, c: pygame.draw.line(s, c, a, b, w))

    def finish(self):
        return pygame.transform.smoothscale(self.s, (CELL, CELL))


# ----------------------------------------------------------------------------
# Shape helpers
# ----------------------------------------------------------------------------
DIAMOND = [(32, 32), (64, 48), (32, 64), (0, 48)]


def _sample(rng, n, margin=0.72, y_min=34, y_max=62):
    """n random points guaranteed to sit inside the tile's diamond."""
    pts = []
    tries = 0
    while len(pts) < n and tries < n * 60:
        tries += 1
        x = rng.uniform(4, 60)
        y = rng.uniform(y_min, y_max)
        if abs(x - 32) / 32 + abs(y - 48) / 16 <= margin:
            pts.append((x, y))
    return pts


def _stroke(k, color, pts, width=2.0):
    """Flat stroke with round caps and round joins."""
    for i in range(len(pts) - 1):
        k.line(color, pts[i], pts[i + 1], width)
    r = width * 0.5
    for (x, y) in pts:
        k.circ(color, x, y, r)


def _shadow(k, cx=32.0, cy=48.0, rx=14.0, ry=5.0, alpha=62):
    k.ell((20, 34, 54, alpha), cx, cy + 1.5, rx, ry)


def _facet_tri(k, top, bl, br, col, light_left=True, contrast=0.14):
    """A triangle split down the middle into a light and a dark facet."""
    mid = ((bl[0] + br[0]) * 0.5, (bl[1] + br[1]) * 0.5)
    k.poly(col, [top, br, bl])
    lcol = shade(col, 1.0 + contrast) if light_left else shade(col, 1.0 - contrast)
    rcol = shade(col, 1.0 - contrast) if light_left else shade(col, 1.0 + contrast)
    k.poly(lcol, [top, mid, bl])
    k.poly(rcol, [top, br, mid])


def _shard(k, base, tip, w, col=CYAN, lightc=CYAN_L, darkc=CYAN_D, edge=(34, 132, 168)):
    """A faceted crystal shard from base to tip (flat facets, coloured edge)."""
    bx, by = base
    tx, ty = tip
    h = by - ty
    sy = by - h * 0.27
    lx = bx + (tx - bx) * 0.30 - w * 0.55
    rx = bx + (tx - bx) * 0.30 + w * 0.55
    bl = (bx - w * 0.36, by)
    br = (bx + w * 0.36, by)
    mid = (bx + (tx - bx) * 0.12, by)
    pts = [(tx, ty), (rx, sy), br, bl, (lx, sy)]
    k.poly(col, pts)
    k.poly(lightc, [(tx, ty), (lx, sy), bl, mid])
    k.poly(darkc, [(tx, ty), (rx, sy), br, mid])
    if edge is not None:
        k.poly(edge, pts, 1.1)
    k.circ((255, 255, 255, 180), tx + (mid[0] - tx) * 0.32, ty + (mid[1] - ty) * 0.32, max(0.65, w * 0.075))


def _grass_tuft(k, x, y, s=1.0, col=None):
    col = col or (104, 182, 74)
    k.poly(shade(col, 0.88), [(x - 4.2 * s, y + 0.4), (x - 2.2 * s, y - 4.4 * s), (x - 0.4 * s, y + 0.4)])
    k.poly(col, [(x - 2.4 * s, y + 0.4), (x - 0.2 * s, y - 5.6 * s), (x + 2.2 * s, y + 0.4)])
    k.poly(shade(col, 1.12), [(x + 0.4 * s, y + 0.4), (x + 2.8 * s, y - 4.8 * s), (x + 5.0 * s, y + 0.4)])


def _flower(k, x, y, col, r=1.9, stem_col=None):
    stem_col = stem_col or shade(GRASS, 0.78)
    _stroke(k, stem_col, [(x, y + 4.0), (x, y)], 1.3)
    for a in range(5):
        ang = a * math.tau / 5 + 0.35
        k.circ(col, x + math.cos(ang) * r, y + math.sin(ang) * r * 0.85, r * 0.8)
    k.circ((255, 204, 82), x, y, r * 0.62)


# ----------------------------------------------------------------------------
# Terrain tiles (64x32 diamond, centre = 32,48)
# ----------------------------------------------------------------------------

def _tile_base(k, base):
    k.poly(base, DIAMOND)
    k.poly(shade(base, 1.05), [(0, 48), (32, 32), (64, 48)])
    k.poly(shade(base, 0.95), [(0, 48), (64, 48), (32, 64)])
    k.poly(shade(base, 0.84), DIAMOND, 1.0)


def tile_grass(k, variant):
    rng = random.Random(100 + variant)
    base = GRASS_B if variant == 1 else GRASS
    _tile_base(k, base)
    if variant == 1:
        for x, y in _sample(rng, 2, 0.5):
            k.ell(shade(base, 0.93), x, y, 8.5, 3.4)
    for x, y in _sample(rng, 4, 0.58, 42, 58):
        light_tuft = rng.random() < 0.55
        _grass_tuft(k, x, y, rng.uniform(0.72, 0.95),
                    shade(GRASS, 1.34) if light_tuft else shade(GRASS, 0.78))


def tile_grass_flowers(k):
    rng = random.Random(303)
    _tile_base(k, GRASS)
    for i, (x, y) in enumerate(_sample(rng, 5, 0.55, 40, 58)):
        _flower(k, x, y, FLOWER_COLS[i % len(FLOWER_COLS)], rng.uniform(1.7, 2.1))
    for x, y in _sample(rng, 2, 0.5, 44, 58):
        _grass_tuft(k, x, y, 0.76, shade(GRASS, 1.3))


def tile_path(k):
    rng = random.Random(404)
    _tile_base(k, PATH)
    for x, y in _sample(rng, 5, 0.58):
        rx, ry = rng.uniform(2.4, 3.8), rng.uniform(1.4, 2.0)
        k.ell(shade(PATH, 0.80), x, y + 0.9, rx, ry)
        k.ell(shade(PATH, 1.09), x, y - 0.15, rx, ry)


def tile_cobble(k):
    rng = random.Random(505)
    k.poly(shade(COBBLE, 0.78), DIAMOND)
    rows = ((38.5, 1), (45.0, 0), (51.5, 1), (58.0, 0))
    for row_i, (y, odd) in enumerate(rows):
        for i in range(5):
            x = 32 + (i - 2.0) * 11.0 + (5.5 if odd else 0)
            if abs(x - 32) / 32 + abs(y - 48) / 16 <= 0.80:
                col = (COBBLE, shade(COBBLE, 1.07), shade(COBBLE, 0.93))[(row_i + i) % 3]
                k.ell(shade(COBBLE, 0.68), x, y + 1.1, 4.9, 2.9)
                k.ell(col, x, y, 4.6, 2.6)
    k.poly(shade(COBBLE, 0.66), DIAMOND, 1.0)


def tile_stone(k):
    rng = random.Random(606)
    _tile_base(k, STONE)
    k.poly(shade(STONE, 1.13), [(16, 42), (30, 36), (45, 40), (32, 47)])
    k.poly(shade(STONE, 0.87), [(30, 52), (46, 50), (50, 56), (34, 60)])
    pts = sorted(_sample(rng, 3, 0.48, 43, 55), key=lambda p: p[0])
    _stroke(k, shade(STONE, 0.78), pts, 1.3)


def tile_sand(k):
    rng = random.Random(707)
    _tile_base(k, SAND)
    for x, y in _sample(rng, 2, 0.5, 42, 56):
        _stroke(k, shade(SAND, 0.88), [(x - 6, y + 0.8), (x - 1, y - 1.0), (x + 4, y + 0.6)], 1.9)
    for x, y in _sample(rng, 3, 0.58, 40, 58):
        k.circ(shade(SAND, 1.14), x, y, 1.25)


def tile_moss(k):
    rng = random.Random(808)
    _tile_base(k, MOSS)
    for x, y in _sample(rng, 3, 0.55):
        k.ell(shade(MOSS, 0.87), x, y, rng.uniform(6.5, 9.0), rng.uniform(2.6, 3.6))
    for x, y in _sample(rng, 3, 0.55, 42, 58):
        _grass_tuft(k, x, y, 0.8, shade(MOSS, 1.28))
    for x, y in _sample(rng, 2, 0.46, 42, 56):
        _stroke(k, (240, 230, 212), [(x, y), (x, y - 1.6)], 1.7)
        k.ell((240, 98, 96), x, y - 3.2, 3.0, 2.0)
        k.circ((255, 190, 180), x - 0.8, y - 3.8, 0.8)


def tile_water(k, frame):
    rng = random.Random(900)
    k.poly(WATER, DIAMOND)
    k.poly(shade(WATER, 1.05), [(0, 48), (32, 32), (64, 48)])
    k.poly(shade(WATER, 0.95), [(0, 48), (64, 48), (32, 64)])
    for x, y in _sample(rng, 2, 0.5):
        k.ell(shade(WATER, 0.90), x, y, 8.5, 3.4)
    shift = (frame - 1) * 4.5
    rng2 = random.Random(901)
    wave = shade(WATER, 1.30)
    for x, y in _sample(rng2, 3, 0.52, 39, 58):
        xx = 32 + ((x - 32 + shift + 32) % 64) - 32
        if abs(xx - 32) / 32 + abs(y - 48) / 16 > 0.70:
            xx = x
        _stroke(k, wave, [(xx - 5.5, y), (xx - 2.2, y - 1.3), (xx + 1.5, y + 0.3), (xx + 5.0, y - 0.8)], 1.7)
    if frame == 2:
        k.circ(shade(WATER, 1.48), 32 + shift, 42.5, 1.3)
    k.poly(shade(WATER, 0.78), DIAMOND, 1.0)


def tile_waste(k):
    rng = random.Random(1010)
    base = WASTE
    _tile_base(k, base)
    for x, y in _sample(rng, 3, 0.55):
        k.ell(shade(base, 0.87), x, y, rng.uniform(6.5, 9.0), rng.uniform(2.6, 3.6))
    ring = shade(base, 1.46)
    k.ell((36, 20, 70, 90), 32, 48, 21, 10)
    k.ell(ring, 32, 48, 17.5, 8.2, 2.2)
    k.ell(shade(ring, 1.16), 32, 48, 9.5, 4.5, 1.8)
    k.ell(ring, 32, 48, 3.4, 1.7)
    for a in range(4):
        ang = a * math.pi / 2 + 0.78
        k.circ(shade(ring, 1.2), 32 + math.cos(ang) * 13.5, 48 + math.sin(ang) * 6.2, 1.5)


# ----------------------------------------------------------------------------
# Nature props & decals (anchor = 32,48)
# ----------------------------------------------------------------------------

def prop_pine(k):
    _shadow(k, rx=15, ry=5.5)
    k.rect(WOOD_D, 28.2, 35, 7.6, 13, 2.4)
    k.rect(WOOD, 29.2, 35, 5.6, 13, 2.0)
    tiers = (
        ((32, 22.0), (11, 43), (53, 43), (46, 160, 100)),
        ((32, 13.5), (16, 34), (48, 34), (58, 182, 116)),
        ((32, 4.0), (21, 24), (43, 24), (76, 202, 134)),
    )
    for top, bl, br, col in tiers:
        _facet_tri(k, top, bl, br, col, light_left=True, contrast=0.16)


def prop_tree(k):
    _shadow(k, rx=15, ry=5.5)
    k.rect(WOOD_D, 28.2, 34, 7.6, 14, 2.4)
    k.rect(WOOD, 29.4, 34, 4.6, 14, 2.0)
    dark_c, mid_c, light_c = (44, 148, 94), (62, 176, 116), (96, 208, 144)
    for cx, cy, r in ((21.5, 29.0, 11.5), (42.5, 29.0, 11.5), (32.0, 31.0, 10.5)):
        k.circ(dark_c, cx, cy, r)
    k.circ(mid_c, 32.0, 25.0, 14.0)
    k.circ(mid_c, 23.5, 27.8, 8.4)
    k.circ(mid_c, 41.0, 27.8, 8.0)
    k.circ(light_c, 27.2, 19.4, 6.4)
    k.circ(light_c, 38.8, 23.6, 3.6)
    k.circ(shade(light_c, 1.14), 24.4, 16.8, 2.4)


def prop_bush(k):
    _shadow(k, rx=12.5, ry=4.6)
    dark_c, mid_c, light_c = (46, 148, 96), (64, 176, 116), (98, 208, 146)
    k.circ(dark_c, 23.0, 42.5, 8.5)
    k.circ(dark_c, 41.0, 42.5, 8.5)
    k.circ(mid_c, 32.0, 39.5, 10.6)
    k.circ(light_c, 27.4, 35.0, 4.8)
    for bx, by in ((24.5, 41.0), (36.5, 43.0), (32.5, 36.5), (42.0, 39.5)):
        k.circ((235, 74, 92), bx, by, 2.3)
        k.circ((255, 168, 176), bx - 0.7, by - 0.7, 0.8)


def prop_boulder(k):
    _shadow(k, rx=17, ry=5.6)
    pts = [(11, 46), (15, 32), (26, 22), (41, 21), (51, 31), (53, 42), (47, 48), (20, 48)]
    k.poly(ROCK, pts)
    k.poly(shade(ROCK, 1.16), [(15, 32), (26, 22), (41, 21), (32, 33), (20, 40)])
    k.poly(shade(ROCK, 0.82), [(53, 42), (47, 48), (22, 46), (32, 40), (44, 38)])
    k.circ(shade(ROCK, 1.32), 24.5, 27.0, 2.0)


def prop_stump(k):
    _shadow(k, rx=13, ry=5)
    body = [(19, 38), (45, 38), (45, 45), (32, 51.5), (19, 45)]
    k.poly(WOOD_D, body)
    k.poly(shade(WOOD, 0.94), [(22, 39), (34, 39), (34, 49), (22, 43)])
    k.ell(WOOD, 32, 38, 13, 5.6)
    k.ell(shade(WOOD, 1.22), 32, 37.6, 10.4, 4.2)
    k.ell(shade(WOOD, 0.78), 32, 38, 6.2, 2.4, 1.2)
    k.circ(shade(WOOD, 0.70), 32, 38, 1.4)


def prop_crystal(k, stage):
    """Mining node. stage = remaining hits (4 full .. 1 almost gone)."""
    rng = random.Random(1100 + stage)
    _shadow(k, rx=16, ry=6)
    k.ell((110, 226, 250, 46), 32, 44.5, 24, 11)
    rock = [(13, 46), (18, 38), (29, 35), (42, 36), (51, 43), (47, 49), (22, 50)]
    k.poly(ROCK, rock)
    k.poly(shade(ROCK, 1.16), [(18, 38), (29, 35), (26, 42), (19, 43)])
    k.poly(shade(ROCK, 0.82), [(51, 43), (47, 49), (30, 49), (38, 43)])
    if stage >= 4:
        _shard(k, (21.5, 41), (13.5, 26), 9.5)
        _shard(k, (42.5, 41), (49.5, 24), 10.0)
        _shard(k, (32, 42.5), (32, 6), 15.0)
    elif stage == 3:
        _shard(k, (22.5, 41), (16, 28), 9.0)
        _shard(k, (42.0, 41), (48, 26.5), 9.5)
        _shard(k, (32, 42.5), (32, 11), 14.0)
        _stroke(k, (30, 138, 170), [(29.5, 24), (35.5, 29), (31, 34)], 1.6)
    elif stage == 2:
        _shard(k, (24.0, 42), (21.5, 26), 10.5)
        _shard(k, (38.5, 43), (36.5, 18), 12.0)
        _stroke(k, (255, 255, 255, 170), [(37, 23), (38.5, 29)], 1.2)
    else:
        _shard(k, (29.0, 43), (26.5, 32.5), 8.0)
        _shard(k, (36.5, 44), (42.5, 38), 5.5)
    for x, y in _sample(rng, 3, 0.7, 41, 47):
        k.circ(shade(ROCK, 1.1), x, y, 1.2)
    if stage >= 3:
        for sx, sy in ((44, 21), (20, 25)):
            k.line((255, 255, 255, 190), (sx - 2.2, sy), (sx + 2.2, sy), 1.2)
            k.line((255, 255, 255, 190), (sx, sy - 2.2), (sx, sy + 2.2), 1.2)


def decal_rocks(k):
    for cx, cy, rx, ry, col in (
        (25, 46, 4.4, 2.5, ROCK),
        (38, 49.5, 5.2, 2.9, shade(ROCK, 0.9)),
        (30.5, 52, 3.0, 1.8, shade(ROCK, 1.12)),
    ):
        k.ell(shade(col, 0.72), cx, cy + 0.8, rx, ry)
        k.ell(col, cx, cy, rx, ry)
        k.ell(shade(col, 1.2), cx - rx * 0.25, cy - ry * 0.3, rx * 0.4, ry * 0.32)


def decal_flowers(k):
    spots = [(23, 44), (38, 42), (29, 50), (43, 50), (20, 49)]
    for i, (x, y) in enumerate(spots):
        _flower(k, x, y, FLOWER_COLS[i % len(FLOWER_COLS)], 1.8, stem_col=(84, 164, 74))


def decal_grass(k):
    for x, y in ((22, 46), (27, 52), (35, 45), (40, 51), (32, 55), (46, 47)):
        _grass_tuft(k, x, y, 0.9, shade(GRASS, 0.80))


# ----------------------------------------------------------------------------
# Player (4 facings x 4 walk frames + 2 mine frames), anchor = 32,48
# ----------------------------------------------------------------------------
FACING_VEC = {
    "sw": (-0.72, 0.72),
    "se": (0.72, 0.72),
    "nw": (-0.72, -0.72),
    "ne": (0.72, -0.72),
}

SKIN = (255, 210, 166)
SKIN_D = (236, 178, 130)
HOOD = (255, 158, 66)
HOOD_D = (224, 120, 38)
HOOD_L = (255, 190, 112)
TUNIC = (46, 196, 182)
TUNIC_D = (30, 160, 148)
TUNIC_L = (108, 226, 214)
BOOT = (139, 94, 60)
BOOT_D = (104, 66, 42)
SCARF = (255, 209, 102)
SCARF_D = (226, 164, 58)
STEEL = (224, 234, 244)
STEEL_D = (160, 178, 198)
EYE = (44, 52, 78)


def _pickaxe(k, hand, head, width=3.0):
    ux, uy = head[0] - hand[0], head[1] - hand[1]
    length = math.hypot(ux, uy) or 1.0
    ux, uy = ux / length, uy / length
    px, py = -uy, ux
    hl = 8.4
    a = (head[0] - px * hl, head[1] - py * hl)
    b = (head[0] + px * hl, head[1] + py * hl)
    _stroke(k, shade(WOOD_D, 0.95), [hand, head], width + 1.5)
    _stroke(k, (212, 158, 102), [hand, head], width)
    _stroke(k, STEEL_D, [a, b], width + 1.5)
    _stroke(k, STEEL, [a, b], width)
    k.circ(shade(STEEL, 0.88), head[0] - px * hl * 0.45, head[1] - py * hl * 0.45, width * 0.34)


def draw_player(k, facing, mode, frame):
    fx, fy = FACING_VEC[facing]
    side = 1.0 if fx > 0 else -1.0
    up = fy < 0

    if mode == "walk":
        bob = -1.6 if frame % 2 == 1 else 0.0
        lean_x, lean_y = 0.0, 0.0
    else:
        if frame == 1:  # swing / impact
            bob = 1.4
            lean_x, lean_y = fx * 2.0, 1.2
        else:           # wind-up
            bob = -0.8
            lean_x, lean_y = -fx * 1.4, -0.8

    _shadow(k, rx=12.5, ry=5.0)
    bx = 32.0 + lean_x
    by = bob + lean_y

    # back arm
    k.circ(TUNIC_D, bx - fx * 8.5, 30.5 + by, 3.4)

    # legs (feet stay on the ground, they only lift while striding)
    spread = 2.4 if frame == 0 else (-2.4 if frame == 2 else 0.0)
    for i, lx in enumerate((27.2, 36.6)):
        s = 1.0 if i == 0 else -1.0
        x = lx + fx * spread * s * 0.85
        lift = 2.3 if ((frame == 1 and i == 0) or (frame == 3 and i == 1)) else 0.0
        k.rect(TUNIC_D, x - 3.2, 35.2 - lift, 6.4, 9.8, 2.6)
        k.rect(BOOT, x - 3.8, 42.0 - lift, 7.8, 6.6, 2.4)
        k.rect(BOOT_D, x - 3.8, 46.2 - lift, 7.8, 2.4, 1.6)

    # backpack (behind for down-facing, visible on the back for up-facing)
    if not up:
        px = bx - side * 9.8
        k.rect(PACK, px - 3.8, 26.0 + by, 7.6, 12.4, 2.6)
        k.rect(PACK_D, px - 3.8, 33.4 + by, 7.6, 5.0, 2.4)

    # tunic body
    k.rect(TUNIC, bx - 8.8, 25.0 + by, 17.6, 16.6, 6.4)
    k.rect(TUNIC_D, bx + 2.6, 27.0 + by, 5.2, 12.2, 2.6)
    k.rect(TUNIC_L, bx - 7.2, 26.8 + by, 4.4, 9.6, 2.2)
    k.rect(STRAP, bx - 8.8, 34.2 + by, 17.6, 3.2, 1.4)
    k.rect(SCARF, bx - 2.0, 33.8 + by, 4.0, 4.0, 1.2)

    if up:
        k.rect(PACK, bx - 6.6, 27.2 + by, 13.2, 12.4, 3.2)
        k.rect(PACK_D, bx - 6.6, 34.4 + by, 13.2, 5.0, 2.6)
        k.rect(shade(PACK, 1.16), bx - 4.6, 29.4 + by, 9.2, 3.0, 1.4)
        k.rect(shade(PACK_D, 0.84), bx - 2.2, 32.6 + by, 4.4, 3.6, 1.2)

    # scarf
    k.rect(SCARF, bx - 7.2, 22.9 + by, 14.4, 4.3, 2.2)
    k.rect(SCARF_D, bx - 7.2, 25.4 + by, 14.4, 1.8, 1.0)
    tail = [(bx - fx * 5.0 - side * 2.0, 25.0 + by),
            (bx - fx * 12.0 - side * 3.0, 29.8 + by),
            (bx - fx * 5.4 - side * 0.4, 27.6 + by)]
    k.poly(SCARF_D, [(p[0], p[1] + 1.0) for p in tail])
    k.poly(SCARF, tail)

    # head + hood
    hx = bx + fx * 1.4
    hy = 18.0 + by
    k.circ(HOOD_D, hx, hy + 0.8, 10.9)
    k.circ(HOOD, hx, hy, 10.7)
    k.circ(HOOD_L, hx - 4.6 + fx * 1.6, hy - 4.8, 3.8)

    face_x = hx + fx * 3.3
    face_y = hy + 1.2 + (0.7 if up else 0.0)
    k.circ(SKIN_D, face_x, face_y + 0.7, 7.0)
    k.circ(SKIN, face_x, face_y, 6.8)
    k.ell((146, 92, 56), face_x - fx * 1.4, face_y - 5.1, 5.3, 2.0)

    eye_y = face_y + fy * 1.0 + 0.4
    eye_shift = fx * 1.7
    for ex in (face_x + eye_shift - 2.5, face_x + eye_shift + 2.5):
        k.circ(EYE, ex, eye_y, 1.45)
        k.circ((255, 255, 255), ex - 0.5, eye_y - 0.55, 0.55)
    k.ell((186, 112, 88), face_x + eye_shift, face_y + 3.5 + fy * 0.4, 1.5, 0.9)

    feather = [(hx - fx * 1.8, hy - 8.4),
               (hx - fx * 5.6 - side * 2.2, hy - 14.8),
               (hx + 1.4 - fx * 2.4, hy - 9.4)]
    k.poly(shade(SCARF, 0.86), [(p[0], p[1] + 0.9) for p in feather])
    k.poly(SCARF, feather)

    if mode == "mine":
        hand = (bx + fx * 7.6, 28.5 + by + fy * 1.4)
        if frame == 0:
            head = (32.0 - side * 9.5 + fx * 2.0, 7.2 + by)
        else:
            head = (32.0 + fx * 25.0, 34.0 + fy * 11.0 + by)
        _pickaxe(k, hand, head, 2.9)

    # front arm + hand
    ax = bx + fx * 11.0
    ay = 31.2 + by + fy * 1.2
    k.circ(TUNIC_D, ax + 0.4, ay + 0.8, 3.6)
    k.circ(TUNIC, ax, ay, 3.5)
    k.circ(SKIN_D, ax + fx * 2.4, ay + 2.5 + fy * 0.6, 2.4)
    k.circ(SKIN, ax + fx * 2.2, ay + 2.0 + fy * 0.6, 2.2)


# ----------------------------------------------------------------------------
# Slimes (4-frame hop cycle), anchor = 32,48
# ----------------------------------------------------------------------------
SLIME_SHAPE = {
    "green": dict(rx=15.0, ry=13.0, squash=(0.82, 1.0, 1.15, 1.0)),
    "purple": dict(rx=13.4, ry=11.6, squash=(0.82, 1.0, 1.15, 1.0)),
    "brute": dict(rx=19.0, ry=16.0, squash=(0.84, 1.0, 1.12, 1.0)),
    "king": dict(rx=21.5, ry=18.0, squash=(0.88, 1.0, 1.09, 1.0)),
}


def draw_slime(k, kind, frame):
    base, dark, light = SLIME_COLORS[kind]
    shape = SLIME_SHAPE[kind]
    rx, ry = shape["rx"], shape["ry"]
    squash = shape["squash"][frame]
    wsc = 1.0 + (1.0 - squash) * 0.5
    bw = rx * wsc
    bh = ry * squash
    cx = 32.0
    g = 48.0
    cy = g - bh

    _shadow(k, cy=g - 0.5, rx=bw * 0.95, ry=5.0)

    if kind == "brute":
        for s in (-1.0, 1.0):
            b = (cx + s * bw * 0.60, cy - bh * 0.45)
            t = (cx + s * bw * 0.86, cy - bh * 0.98)
            i = (cx + s * bw * 0.38, cy - bh * 0.72)
            k.poly((234, 214, 188), [b, t, i])
            k.poly((255, 242, 222), [b, t, (cx + s * bw * 0.52, cy - bh * 0.62)])

    k.ell(dark, cx, cy, bw, bh)
    k.ell(base, cx, cy - bh * 0.07, bw * 0.965, bh * 0.92)
    k.ell(light, cx - bw * 0.34, cy - bh * 0.42, bw * 0.30, bh * 0.25)
    k.ell((255, 255, 255, 200), cx - bw * 0.43, cy - bh * 0.50, bw * 0.115, bh * 0.085)

    eye_y = cy - bh * 0.08
    eye_dx = bw * 0.36
    for s in (-1.0, 1.0):
        ex = cx + s * eye_dx
        k.ell((252, 253, 255), ex, eye_y, bw * 0.175, bh * 0.215)
        k.ell(EYE, ex - s * 0.3, eye_y + bh * 0.03, 2.2, 2.55)
        k.circ((255, 255, 255), ex - s * 0.3 - 0.65, eye_y + bh * 0.03 - 0.85, 0.7)
    k.ell(EYE, cx, eye_y + bh * 0.40, 2.5, 1.25)

    if kind in ("brute", "king"):
        for s in (-1.0, 1.0):
            ex = cx + s * eye_dx
            _stroke(k, EYE, [(ex - bw * 0.19, eye_y - bh * 0.32), (ex + bw * 0.19, eye_y - bh * 0.17)], 2.4)

    if kind == "king":
        top = cy - bh
        cb = top + 4.5
        crown = [
            (cx - 10.0, cb), (cx - 12.0, cb - 9.5), (cx - 5.5, cb - 5.0),
            (cx, cb - 12.0), (cx + 5.5, cb - 5.0), (cx + 12.0, cb - 9.5),
            (cx + 10.0, cb),
        ]
        k.poly(GOLD_D, [(p[0], p[1] + 1.0) for p in crown])
        k.poly(GOLD, crown)
        k.poly(shade(GOLD, 1.2), [(cx - 10.0, cb - 0.5), (cx - 12.0, cb - 9.5),
                                  (cx - 5.5, cb - 5.0), (cx - 3.2, cb - 0.5)])
        for gx, col in ((cx - 6.6, (92, 216, 244)), (cx, (244, 92, 104)), (cx + 6.6, (92, 216, 244))):
            k.circ(col, gx, cb - 2.4, 1.6)
            k.circ((255, 255, 255), gx - 0.45, cb - 2.85, 0.5)


# ----------------------------------------------------------------------------
# Effects (anchor = 32,32) - procedural fallbacks; Kenney particles override these
# ----------------------------------------------------------------------------

def fx_explosion(k, frame):
    t = (frame + 1) / 4.0
    cx, cy = 32.0, 34.0
    r = 7.0 + 20.0 * t
    a = int(235 * (1.0 - t * 0.72))
    k.circ((255, 136, 62, a), cx, cy, r)
    k.circ((255, 196, 92, min(255, a + 10)), cx, cy, r * 0.68)
    k.circ((255, 246, 204, min(255, a + 10)), cx, cy, r * 0.36)
    if frame in (1, 2):
        for i in range(8):
            ang = i * math.tau / 8 + 0.3
            r0, r1 = r * 1.05, r * 1.3 + 2.0
            _stroke(k, (255, 196, 96, 220),
                    [(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0 * 0.85),
                     (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1 * 0.85)], 2.2)
    if frame == 3:
        for i in range(5):
            ang = i * 1.3 + 0.5
            k.circ((120, 112, 128, 130), cx + math.cos(ang) * 20, cy + math.sin(ang) * 12, 5.5)


def fx_frost(k, frame):
    t = (frame + 1) / 4.0
    rx = 9.0 + 22.0 * t
    ry = rx * 0.5
    a = int(235 * (1.0 - t * 0.74))
    k.ell((116, 224, 250, int(a * 0.22)), 32, 32, rx, ry)
    k.ell((126, 228, 252, a), 32, 32, rx, ry, 2.6)
    k.ell((220, 250, 255, min(255, a + 10)), 32, 32, rx * 0.7, ry * 0.7, 1.8)
    for i in range(6):
        ang = i * math.tau / 6 + frame * 0.45
        px = 32 + math.cos(ang) * rx * 0.86
        py = 32 + math.sin(ang) * ry * 0.86
        k.circ((232, 252, 255, min(255, a + 20)), px, py, 1.9)


# ----------------------------------------------------------------------------
# Projectiles & procedural HUD icon glyphs (anchor = 32,32)
# ----------------------------------------------------------------------------

def proj_arrow(k):
    _stroke(k, WOOD_D, [(12, 32), (44, 32)], 5.6)
    _stroke(k, (214, 160, 102), [(12, 32), (44, 32)], 3.4)
    head = [(53, 32), (36.5, 23.0), (41.5, 32), (36.5, 41.0)]
    k.poly((224, 234, 244), head)
    fletch = [(12, 32), (21, 23.0), (28, 32), (21, 41.0)]
    k.poly(CYAN, fletch)
    k.poly(CYAN_L, [(12, 32), (21, 23.0), (24.5, 27.5), (17, 32)])


def proj_mortar(k):
    k.circ((46, 54, 74), 32, 34, 13.2)
    k.circ(IRON, 32, 34, 12.2)
    k.ell(shade(IRON, 1.28), 27.0, 29.0, 5.0, 3.6)
    k.rect((58, 68, 90), 27.4, 17.6, 9.2, 6.2, 2.4)
    _stroke(k, WOOD_L, [(32, 18), (33.6, 12.6), (38.6, 10.4)], 2.2)
    k.circ((255, 160, 60), 40.4, 9.4, 3.2)
    k.circ((255, 230, 136), 40.4, 9.4, 1.7)


def _glyph_pickaxe(k):
    hand = (16.0, 50.0)
    top = (42.0, 20.0)
    ux, uy = top[0] - hand[0], top[1] - hand[1]
    L = math.hypot(ux, uy)
    ux, uy = ux / L, uy / L
    px, py = -uy, ux
    _stroke(k, WHITE, [hand, top], 5.0)
    a = (top[0] - px * 16.0, top[1] - py * 16.0)
    b = (top[0] + px * 16.0, top[1] + py * 16.0)
    _stroke(k, WHITE, [a, b], 6.6)
    for s, tip in ((-1.0, a), (1.0, b)):
        ex = tip[0] + px * s * 2.0 - ux * 4.4
        ey = tip[1] + py * s * 2.0 - uy * 4.4
        _stroke(k, WHITE, [tip, (ex, ey)], 3.2)


def _glyph_frost(k):
    cx, cy = 32.0, 32.0
    for i in range(6):
        ang = i * math.pi / 3
        ex, ey = cx + math.cos(ang) * 21.5, cy + math.sin(ang) * 21.5
        _stroke(k, WHITE, [(cx, cy), (ex, ey)], 3.4)
        for f in (0.56, 0.82):
            bx, by = cx + math.cos(ang) * 21.5 * f, cy + math.sin(ang) * 21.5 * f
            for s in (-1.0, 1.0):
                a2 = ang + s * 0.95
                _stroke(k, WHITE, [(bx, by), (bx + math.cos(a2) * 6.6, by + math.sin(a2) * 6.6)], 2.8)
    k.circ(WHITE, cx, cy, 4.4)


def _glyph_crystal(k):
    k.poly(WHITE, [(32, 9), (48, 32), (32, 55), (16, 32)])


def _glyph_spire(k):
    k.rect(WHITE, 19, 42, 26, 10, 3)
    k.rect(WHITE, 24, 18, 16, 26, 2)
    k.rect(WHITE, 20, 10, 6, 12, 2)
    k.rect(WHITE, 29, 10, 6, 12, 2)
    k.rect(WHITE, 38, 10, 6, 12, 2)


def _glyph_mortar(k):
    pts = []
    for i in range(12):
        ang = i * math.tau / 12 - math.pi / 2
        r = 22.0 if i % 2 == 0 else 13.0
        pts.append((32 + math.cos(ang) * r, 32 + math.sin(ang) * r))
    k.poly(WHITE, pts)


def _glyph_repair(k):
    k.circ(WHITE, 24.0, 26.0, 11.4)
    k.circ(WHITE, 40.0, 26.0, 11.4)
    k.poly(WHITE, [(12.7, 31.0), (51.3, 31.0), (32.0, 53.0)])


def _glyph_flame(k):
    pts = [(32, 8), (44, 26), (47, 37), (42, 47), (32, 52), (22, 47), (17, 37), (21, 26), (27, 19)]
    k.poly(WHITE, pts)


def _glyph_skull(k):
    k.circ(WHITE, 32, 27.0, 17.0)
    k.rect(WHITE, 22.5, 34.0, 19.0, 12.5, 4.0)


def _glyph_coin(k):
    k.circ(WHITE, 32, 32, 21, 6.2)
    k.poly(WHITE, [(32, 22), (40, 32), (32, 42), (24, 32)])


def _glyph_upgrade(k):
    k.poly(WHITE, [(32, 9), (53, 33.5), (41.5, 33.5), (41.5, 51), (22.5, 51), (22.5, 33.5), (11, 33.5)])


GLYPH_DRAWERS = {
    "icon_pickaxe": _glyph_pickaxe,
    "icon_frost": _glyph_frost,
    "icon_crystal": _glyph_crystal,
    "icon_spire": _glyph_spire,
    "icon_mortar": _glyph_mortar,
    "icon_repair": _glyph_repair,
    "icon_flame": _glyph_flame,
    "icon_skull": _glyph_skull,
    "icon_coin": _glyph_coin,
    "icon_upgrade": _glyph_upgrade,
}
GLYPH_ICON_COLORS = {
    "icon_pickaxe": (232, 238, 250),
    "icon_frost": (150, 236, 252),
    "icon_crystal": (120, 234, 250),
    "icon_spire": (255, 196, 96),
    "icon_mortar": (255, 136, 74),
    "icon_repair": (255, 116, 128),
    "icon_flame": (255, 176, 76),
    "icon_skull": (234, 230, 214),
    "icon_coin": (250, 208, 78),
    "icon_upgrade": (118, 226, 138),
}


# ----------------------------------------------------------------------------
# Buildings (anchor = 32,48)
# ----------------------------------------------------------------------------

def bld_camp(k, lit=True):
    _shadow(k, rx=19, ry=7.5)
    if lit:
        k.ell((255, 170, 78, 44), 32, 44.5, 26, 12)
    stone_cols = ((150, 162, 178), (176, 188, 202), (132, 144, 160))
    for i in range(8):
        a = i * math.pi / 4 + 0.35
        sx = 32 + math.cos(a) * 16.5
        sy = 48 + math.sin(a) * 7.2
        r = 4.4 if i % 2 == 0 else 3.8
        col = stone_cols[i % 3]
        k.ell(shade(col, 0.74), sx, sy + 0.8, r, r * 0.62)
        k.ell(col, sx, sy, r, r * 0.62)
        k.ell(shade(col, 1.18), sx - 1.0, sy - 0.8, r * 0.5, r * 0.3)
    wood_a, wood_b = ((176, 118, 70), (140, 90, 52)) if lit else ((104, 90, 96), (82, 70, 78))
    _stroke(k, shade(wood_a, 0.78), [(21, 44), (43, 50)], 5.2)
    _stroke(k, wood_a, [(21, 44), (43, 50)], 3.4)
    _stroke(k, shade(wood_b, 0.78), [(43, 44), (21, 50)], 5.2)
    _stroke(k, wood_b, [(43, 44), (21, 50)], 3.4)
    if lit:
        outer = [(32, 3), (41, 17), (47, 29), (44, 39.5), (37, 46.5), (32, 48),
                 (26, 46), (18, 38), (17, 27), (23, 15)]
        k.poly((255, 128, 44), outer)
        mid = [(32.5, 13), (40, 26.5), (40, 37.5), (35, 45), (29, 45), (23, 36.5), (24, 26.5), (28, 20)]
        k.poly((255, 196, 70), mid)
        core = [(32, 25), (37, 36.5), (34, 43.5), (29, 43.5), (26, 35.5)]
        k.poly((255, 242, 176), core)
        for ex, ey, r, col in ((18, 11, 2.0, (255, 190, 90)), (45, 7, 1.7, (255, 206, 120)),
                               (50, 19, 1.4, (255, 176, 80)), (11, 23, 1.5, (255, 196, 96)),
                               (24, 5, 1.2, (255, 214, 130))):
            k.circ(col, ex, ey, r)
    else:
        for sx, sy, r in ((32, 30, 7.4), (37, 19.5, 5.8), (31, 10.5, 4.2)):
            k.circ((126, 134, 152), sx, sy, r)


def bld_spire(k, lvl):
    _shadow(k, rx=15 + lvl, ry=6.0)
    stone, stone_l, stone_d = (158, 170, 186), (194, 204, 216), (122, 134, 150)
    bw = 15.0 + lvl * 1.2
    k.ell(stone_d, 32, 46, bw, bw * 0.42)
    k.ell(stone, 32, 45.0, bw * 0.96, bw * 0.38)
    k.ell(stone_l, 32, 43.6, bw * 0.80, bw * 0.28)
    for i in range(3):
        k.circ(shade(stone, 0.86 + 0.1 * (i % 2)), 24 + i * 8, 47.2 + (i % 2) * 1.2, 2.1)
    top_y = [24.0, 20.0, 16.0][lvl - 1]
    k.rect(WOOD_D, 29.2, top_y, 5.6, 47 - top_y, 1.8)
    k.rect(WOOD, 30.2, top_y + 0.8, 3.6, 45.5 - top_y, 1.6)
    k.rect(WOOD_L, 30.8, top_y + 2.0, 1.4, 42 - top_y, 0.8)
    k.rect(shade(WOOD_D, 0.86), 21.8, top_y + 5.2, 20.4, 4.2, 1.6)
    k.rect(WOOD_L, 22.4, top_y + 5.2, 19.2, 2.8, 1.2)
    px, py = 36.0, top_y + 9.0
    pen = [(px, py), (px + 12.0 + lvl * 2.0, py + 4.6), (px, py + 9.2)]
    k.poly((255, 178, 64), pen)
    k.poly((255, 208, 112), [(px, py), (px + 12.0 + lvl * 2.0, py + 4.6), (px, py + 4.9)])
    _stroke(k, (255, 232, 170), [(px + 2.2, py + 4.6), (px + 6.5 + lvl, py + 4.6)], 1.5)
    if lvl >= 2:
        band_y = 34.0 if lvl == 2 else 31.0
        k.rect(shade(WOOD_D, 0.8), 29.1, band_y, 5.8, 3.8, 1.0)
        k.rect((196, 206, 220), 30.0, band_y + 0.8, 4.0, 2.2, 0.8)
    if lvl == 1:
        k.circ((44, 176, 196), 32, top_y - 2.6, 4.0)
        k.circ((126, 224, 236), 30.8, top_y - 3.8, 1.4)
    elif lvl == 2:
        k.rect((122, 134, 150), 26.4, top_y - 6.0, 11.2, 6.8, 2.2)
        k.rect((164, 176, 192), 27.4, top_y - 5.0, 9.2, 4.8, 1.8)
        gem = [(32, top_y - 13.8), (36.4, top_y - 7.4), (32, top_y - 3.0), (27.6, top_y - 7.4)]
        k.poly((255, 198, 76), gem)
        k.poly((255, 228, 140), [(32, top_y - 13.8), (32, top_y - 3.0), (27.6, top_y - 7.4)])
    else:
        k.rect((248, 204, 78), 29.4, top_y + 12.0, 5.2, 3.2, 1.0)
        gem = [(32, top_y - 15.5), (38.0, top_y - 9.0), (32, top_y - 2.0), (26.0, top_y - 9.0)]
        k.poly(CYAN, gem)
        k.poly(CYAN_L, [(32, top_y - 15.5), (32, top_y - 2.0), (26.0, top_y - 9.0)])
        k.poly(CYAN_D, [(32, top_y - 15.5), (38.0, top_y - 9.0), (32, top_y - 2.0)])
        k.circ((255, 255, 255, 220), 30.8, top_y - 10.2, 1.2)
        k.ell((150, 238, 252, 56), 32, top_y - 9.0, 11.0, 5.0)


def bld_frost(k, lvl):
    _shadow(k, rx=15 + lvl, ry=6.0)
    k.ell((118, 222, 250, 40), 32, 44.5, 21 + lvl * 1.5, 9.5 + lvl * 0.8)
    bw = 14.0 + lvl * 1.3
    stone, stone_l, stone_d = (150, 162, 186), (192, 202, 220), (110, 122, 148)
    k.ell(stone_d, 32, 47, bw, bw * 0.42)
    k.ell(stone, 32, 46.2, bw * 0.94, bw * 0.37)
    top_y = [30.0, 25.0, 20.0][lvl - 1]
    half_bot = 7.0 + lvl
    half_top = 5.4 + lvl * 0.8
    body = [(32 - half_bot, 47), (32 - half_top, top_y), (32 + half_top, top_y), (32 + half_bot, 47)]
    k.poly(stone, body)
    k.poly(stone_l, [(32 - half_top, top_y), (32 - half_top + 4.4, top_y),
                     (32 - half_bot + 4.6, 46.0), (32 - half_bot, 46.0)])
    k.poly(stone_d, [(32 + half_top - 3.8, top_y), (32 + half_top, top_y),
                     (32 + half_bot, 46.0), (32 + half_bot - 3.8, 46.0)])
    k.ell((210, 232, 248), 32, top_y + 2.2, 10.0 + lvl * 0.8, 3.6 + lvl * 0.4)
    k.ell((244, 252, 255), 32, top_y + 0.8, 9.4 + lvl * 0.8, 4.0 + lvl * 0.5)
    for i in range(lvl + 1):
        rx_ = 32 - lvl * 2.6 + i * (5.2 if lvl > 1 else 4.0)
        k.circ((130, 226, 250), rx_, 39.5 + (i % 2) * 2.4, 1.4)
    base_y = top_y - 2.5
    tip_y = top_y - (9.0 + lvl * 3.0)
    if lvl >= 2:
        _shard(k, (24.5, base_y), (15.0, base_y - 6.5), 6.5)
        _shard(k, (39.5, base_y), (49.0, base_y - 6.5), 6.5)
    _shard(k, (32.0, base_y + 1.0), (32.0, tip_y), 11.0 + lvl * 1.8)
    if lvl >= 3:
        k.ell((196, 246, 255, 200), 32, (base_y + tip_y) / 2, 15.5, 7.0, 1.5)
        for ix in (24.5, 40.0):
            ice = [(ix, top_y + 3.4), (ix + 2.0, top_y + 8.4), (ix + 4.0, top_y + 3.4)]
            k.poly((208, 242, 252), ice)


def bld_mortar(k, lvl):
    _shadow(k, rx=16 + lvl, ry=6.2)
    k.ell((255, 150, 60, 34), 32, 44.5, 22, 9.5)
    bw = 15.0 + lvl * 1.3
    k.ell(WOOD_D, 32, 46, bw, bw * 0.44)
    k.ell(WOOD, 32, 45.0, bw * 0.94, bw * 0.39)
    k.ell(WOOD_L, 32, 44.0, bw * 0.74, bw * 0.26)
    base = (24.5, 41.5)
    length = [17.0, 19.5, 22.0][lvl - 1]
    ang = -math.radians(52)
    tip = (base[0] + math.cos(ang) * length, base[1] + math.sin(ang) * length)
    thick = [12.5, 14.0, 15.5][lvl - 1]
    _stroke(k, IRON_D, [base, tip], thick + 2.6)
    k.circ(IRON_D, base[0], base[1], (thick + 2.6) / 2)
    k.circ(IRON_D, tip[0], tip[1], (thick + 2.6) / 2)
    _stroke(k, IRON, [base, tip], thick)
    k.circ(IRON, base[0], base[1], thick / 2)
    k.circ(IRON, tip[0], tip[1], thick / 2)
    ux, uy = tip[0] - base[0], tip[1] - base[1]
    L = math.hypot(ux, uy)
    px, py = -uy / L, ux / L
    _stroke(k, IRON_L, [(base[0] - px * thick * 0.24, base[1] - py * thick * 0.24),
                        (tip[0] - px * thick * 0.24, tip[1] - py * thick * 0.24)], 2.2)
    for f in (0.32, 0.68):
        bx_, by_ = base[0] + ux * f, base[1] + uy * f
        band_col = GOLD if (lvl == 3 and f > 0.5) else (172, 184, 204)
        _stroke(k, shade(band_col, 0.72),
                [(bx_ - px * (thick / 2 + 1.4), by_ - py * (thick / 2 + 1.4)),
                 (bx_ + px * (thick / 2 + 1.4), by_ + py * (thick / 2 + 1.4))], 3.2)
        _stroke(k, band_col,
                [(bx_ - px * (thick / 2 + 0.4), by_ - py * (thick / 2 + 0.4)),
                 (bx_ + px * (thick / 2 + 0.4), by_ + py * (thick / 2 + 0.4))], 1.8)
    k.circ(shade(IRON, 0.72), tip[0], tip[1], thick * 0.38)
    k.circ((255, 148, 54), tip[0], tip[1], thick * 0.28)
    k.circ((255, 226, 142), tip[0], tip[1], thick * 0.13)
    for ex, ey, r in ((50, 13 + lvl, 1.5), (54, 19 + lvl, 1.2), (43, 9 + lvl, 1.1)):
        k.circ((255, 186, 90), ex, ey, r)
    if lvl >= 2:
        for cx, cy, r in ((45.5, 46.5, 3.4), (49.8, 43.6, 3.0), (41.0, 45.2, 2.8)):
            k.circ((52, 60, 80), cx, cy, r)
            k.circ(IRON, cx, cy, r * 0.86)
            k.circ(IRON_L, cx - 1.0, cy - 1.0, 0.9)


def bld_rubble(k):
    _shadow(k, rx=15, ry=6)
    chunks = (
        (22, 46, 7.2, 4.2, (140, 150, 164)),
        (38, 47, 8.2, 4.6, (122, 132, 148)),
        (30, 42, 6.2, 4.2, WOOD),
        (43, 42, 5.4, 3.4, (166, 176, 190)),
        (24, 40, 4.8, 3.2, WOOD_L),
    )
    for cx, cy, rx, ry, col in chunks:
        k.ell(shade(col, 0.72), cx, cy + 0.8, rx, ry)
        k.ell(col, cx, cy, rx, ry)
        k.ell(shade(col, 1.2), cx - rx * 0.25, cy - ry * 0.3, rx * 0.4, ry * 0.32)
    for sx, sy, r in ((30, 29, 5.2), (35.5, 21, 4.2)):
        k.circ((150, 156, 172, 80), sx, sy, r)


# ----------------------------------------------------------------------------
# Layout
# ----------------------------------------------------------------------------
LAYOUT = [
    [
        "tile_grass_a", "tile_grass_b", "tile_grass_flowers", "tile_path", "tile_sand", "tile_stone",
        "tile_moss", "tile_water_0", "tile_water_1", "tile_water_2", "tile_waste", "tile_cobble",
    ],
    [
        "prop_pine", "prop_tree", "prop_bush", "prop_boulder", "prop_crystal_4", "prop_crystal_3",
        "prop_crystal_2", "prop_crystal_1", "prop_stump", "decal_rocks", "decal_flowers", "decal_grass",
    ],
    [
        "player_sw_walk0", "player_sw_walk1", "player_sw_walk2", "player_sw_walk3",
        "player_sw_mine0", "player_sw_mine1",
        "player_se_walk0", "player_se_walk1", "player_se_walk2", "player_se_walk3",
        "player_se_mine0", "player_se_mine1",
    ],
    [
        "player_nw_walk0", "player_nw_walk1", "player_nw_walk2", "player_nw_walk3",
        "player_nw_mine0", "player_nw_mine1",
        "player_ne_walk0", "player_ne_walk1", "player_ne_walk2", "player_ne_walk3",
        "player_ne_mine0", "player_ne_mine1",
    ],
    [
        "slime_green_0", "slime_green_1", "slime_green_2", "slime_green_3",
        "slime_purple_0", "slime_purple_1", "slime_purple_2", "slime_purple_3",
        "slime_brute_0", "slime_brute_1", "slime_brute_2", "slime_brute_3",
    ],
    [
        "slime_king_0", "slime_king_1", "slime_king_2", "slime_king_3",
        "fx_explosion_0", "fx_explosion_1", "fx_explosion_2", "fx_explosion_3",
        "fx_frost_0", "fx_frost_1", "fx_frost_2", "fx_frost_3",
    ],
    [
        "proj_arrow", "proj_mortar", "icon_crystal", "icon_pickaxe", "icon_spire", "icon_frost",
        "icon_mortar", "icon_repair", "icon_flame", "icon_skull", "icon_coin", "icon_upgrade",
    ],
    [
        "bld_camp", "bld_spire_1", "bld_spire_2", "bld_spire_3",
        "bld_frost_1", "bld_frost_2", "bld_frost_3",
        "bld_mortar_1", "bld_mortar_2", "bld_mortar_3",
        "bld_rubble", "bld_camp_out",
    ],
]

ANIMATIONS = {
    "tile_water": ["tile_water_0", "tile_water_1", "tile_water_2"],
    "fx_explosion": [f"fx_explosion_{i}" for i in range(4)],
    "fx_frost": [f"fx_frost_{i}" for i in range(4)],
}
for _kind in ENEMY_DEFS:
    ANIMATIONS[f"slime_{_kind}"] = [f"slime_{_kind}_{i}" for i in range(4)]
for _facing in ("sw", "se", "nw", "ne"):
    ANIMATIONS[f"player_{_facing}_walk"] = [f"player_{_facing}_walk{i}" for i in range(4)]
    ANIMATIONS[f"player_{_facing}_mine"] = [f"player_{_facing}_mine{i}" for i in range(2)]

ROW_CATEGORIES = [
    ("tile", "TERRAIN TILES", "64x32 diamonds, anchor (32, 48)"),
    ("prop", "NATURE PROPS", "props + crystal stages, anchor feet"),
    ("player", "PLAYER  SW / SE", "4 walk frames + 2 mine frames"),
    ("player", "PLAYER  NW / NE", "4 walk frames + 2 mine frames"),
    ("enemy", "SLIMES", "4-frame hop cycle, anchor feet"),
    ("enemy/fx", "BOSS + EFFECTS", "King (feet) + fx (centre anchor)"),
    ("icon", "ICONS + PROJECTILES", "HUD icons reuse this atlas"),
    ("building", "BUILDINGS", "camp + 3 towers x 3 levels + rubble"),
]


def anchor_for(name):
    if name.startswith("tile_"):
        return (32, 48)
    if name.startswith(("fx_", "icon_", "proj_")):
        return (32, 32)
    return (32, 48)


# ----------------------------------------------------------------------------
# Rendering dispatcher
# ----------------------------------------------------------------------------

def _render_cell(name):
    over = _kenney_override(name)
    if over is not None:
        return over
    if name in GLYPH_DRAWERS:
        return _glyph_icon_cell(name)
    k = Ink()
    n = name
    if n.startswith("tile_"):
        kind = n[5:]
        if kind == "grass_a":
            tile_grass(k, 0)
        elif kind == "grass_b":
            tile_grass(k, 1)
        elif kind == "grass_flowers":
            tile_grass_flowers(k)
        elif kind == "path":
            tile_path(k)
        elif kind == "sand":
            tile_sand(k)
        elif kind == "stone":
            tile_stone(k)
        elif kind == "moss":
            tile_moss(k)
        elif kind == "cobble":
            tile_cobble(k)
        elif kind == "waste":
            tile_waste(k)
        elif kind.startswith("water_"):
            tile_water(k, int(kind[-1]))
        else:
            raise KeyError(name)
    elif n.startswith("prop_crystal_"):
        prop_crystal(k, int(n[-1]))
    elif n.startswith("prop_"):
        {"prop_pine": prop_pine, "prop_tree": prop_tree, "prop_bush": prop_bush,
         "prop_boulder": prop_boulder, "prop_stump": prop_stump}[n](k)
    elif n.startswith("decal_"):
        {"decal_rocks": decal_rocks, "decal_flowers": decal_flowers, "decal_grass": decal_grass}[n](k)
    elif n.startswith("player_"):
        _, facing, rest = n.split("_")
        if rest.startswith("walk"):
            draw_player(k, facing, "walk", int(rest[4:]))
        else:
            draw_player(k, facing, "mine", int(rest[4:]))
    elif n.startswith("slime_"):
        _, kind, idx = n.split("_")
        draw_slime(k, kind, int(idx))
    elif n.startswith("fx_explosion_"):
        fx_explosion(k, int(n[-1]))
    elif n.startswith("fx_frost_"):
        fx_frost(k, int(n[-1]))
    elif n == "proj_arrow":
        proj_arrow(k)
    elif n == "proj_mortar":
        proj_mortar(k)
    elif n == "bld_camp":
        bld_camp(k, True)
    elif n == "bld_camp_out":
        bld_camp(k, False)
    elif n == "bld_rubble":
        bld_rubble(k)
    elif n.startswith("bld_spire_"):
        bld_spire(k, int(n[-1]))
    elif n.startswith("bld_frost_"):
        bld_frost(k, int(n[-1]))
    elif n.startswith("bld_mortar_"):
        bld_mortar(k, int(n[-1]))
    else:
        raise KeyError(name)
    return k.finish()


def build_sheet():
    """Render every cell. Returns dict name -> 64x64 Surface."""
    frames = {}
    for row in LAYOUT:
        for name in row:
            frames[name] = _render_cell(name)
    return frames


# ----------------------------------------------------------------------------
# Export helpers
# ----------------------------------------------------------------------------

def _font(size, bold=False):
    path = os.path.join(KENNEY_DIR, "fonts", "Kenney Mini Square.ttf")
    if os.path.exists(path):
        f = pygame.font.Font(path, max(8, int(round(size * 0.78))))
    else:
        f = pygame.font.Font(None, size)
    f.set_bold(bold)
    return f


def write_annotated(frames, path, row_titles=None):
    cw, ch = 100, 92
    ml, mt, mr, mb = 236, 96, 18, 16
    W = max(ml + cw * SHEET_COLS + mr, 1330)
    H = mt + ch * SHEET_ROWS + mb + 92
    surf = pygame.Surface((W, H))
    surf.fill((18, 22, 38))
    # subtle header band
    pygame.draw.rect(surf, (24, 29, 50), (0, 0, W, mt), border_radius=0)
    f_title = _font(46, True)
    f_sub = _font(19)
    f_row = _font(22, True)
    f_row_s = _font(16)
    f_name = _font(16)
    f_tag = _font(15)

    surf.blit(f_title.render("ISOMETRIFY  -  spritesheet atlas", True, (238, 243, 255)), (ml, 14))
    surf.blit(f_sub.render("12 x 8 cells of 64 x 64 px  |  amber cross = anchor point  |  names match assets/spritesheet.json",
                           True, (150, 164, 198)), (ml, 60))

    titles = row_titles or ROW_CATEGORIES
    for r in range(SHEET_ROWS):
        tag, title, sub = titles[r]
        ty = mt + r * ch
        surf.blit(f_row.render(title, True, (255, 192, 84)), (12, ty + 16))
        surf.blit(f_row_s.render(sub, True, (150, 164, 198)), (12, ty + 42))
        surf.blit(f_row_s.render("row %d" % r, True, (98, 112, 148)), (12, ty + 62))
        for c in range(SHEET_COLS):
            name = LAYOUT[r][c]
            x = ml + c * cw
            y = ty
            bg = (28, 33, 56) if (r + c) % 2 == 0 else (23, 28, 48)
            pygame.draw.rect(surf, bg, (x, y, cw - 4, ch - 4), border_radius=5)
            ox = x + (cw - 4 - 64) // 2
            surf.blit(frames[name], (ox, y + 6))
            ax, ay = anchor_for(name)
            cx, cy = ox + ax, y + 6 + ay
            pygame.draw.line(surf, (255, 192, 84), (cx - 4, cy), (cx + 4, cy), 1)
            pygame.draw.line(surf, (255, 192, 84), (cx, cy - 4), (cx, cy + 4), 1)
            surf.blit(f_tag.render("%d,%d" % (r, c), True, (104, 118, 154)), (x + 5, y + 5))
            # shrink long frame names so they always fit inside the cell
            nm_img = None
            for fs in (16, 15, 14, 13, 12):
                cand = _font(fs).render(name, True, (206, 218, 242))
                if cand.get_width() <= cw - 10:
                    nm_img = cand
                    break
            if nm_img is None:
                nm_img = cand
            surf.blit(nm_img, (x + 5, y + ch - 25))
    y = mt + ch * SHEET_ROWS + 8
    legend = [
        "ANCHORS   tile / prop / player / slime / building = (32, 48)   icon / projectile / fx = (32, 32)",
        "ANIMATIONS   player_{sw,se,nw,ne}_walk[0..3]   player_*_mine[0..1]   slime_*[0..3]   fx_*[0..3]   tile_water[0..2]",
        "CREDITS   icons + fx cells: Kenney (kenney.nl) CC0 assets, tinted/composed - see assets/kenney/LICENSES.md",
        "REPLACE ME   drop in a PNG atlas with the same 12x8 grid + anchors and every draw call keeps working.",
    ]
    for line in legend:
        surf.blit(f_sub.render(line, True, (176, 190, 222)), (ml, y))
        y += 20
    pygame.image.save(surf, path)


def export_assets(frames, asset_dir):
    os.makedirs(asset_dir, exist_ok=True)
    sheet = pygame.Surface((SHEET_COLS * CELL, SHEET_ROWS * CELL), pygame.SRCALPHA)
    meta = {
        "meta": {
            "cell": CELL,
            "cols": SHEET_COLS,
            "rows": SHEET_ROWS,
            "sheet_size": [SHEET_COLS * CELL, SHEET_ROWS * CELL],
            "tile": {"w": 64, "h": 32, "diamond_centre_in_cell": [32, 48]},
            "anchors": {"tile": [32, 48], "upright": [32, 48], "centre": [32, 32]},
            "note": "Rendering rule: blit(frame, screen_pos - anchor).",
        },
        "frames": {},
        "animations": ANIMATIONS,
    }
    cats = ["tile", "prop", "player", "player", "enemy", "boss_fx", "icon", "building"]
    for r, row in enumerate(LAYOUT):
        for c, name in enumerate(row):
            sheet.blit(frames[name], (c * CELL, r * CELL))
            ax, ay = anchor_for(name)
            meta["frames"][name] = {
                "row": r, "col": c,
                "rect": [c * CELL, r * CELL, CELL, CELL],
                "anchor": [ax, ay],
                "category": cats[r],
            }
    pygame.image.save(sheet, os.path.join(asset_dir, "spritesheet.png"))
    with open(os.path.join(asset_dir, "spritesheet.json"), "w") as fh:
        json.dump(meta, fh, indent=2)
    write_annotated(frames, os.path.join(asset_dir, "spritesheet_annotated.png"))


_CACHE = None


REF_W, REF_H = SHEET_COLS * CELL, SHEET_ROWS * CELL


def load_sheet_file(png_path, json_path=None):
    """Load an external 12x8 spritesheet image of ANY resolution and normalise it to 64px cells.

    The image is rescaled to the reference 768x512 atlas and sliced into the 64x64 frames
    named by LAYOUT (or by a matching spritesheet.json if one sits next to the image /
    is passed explicitly). Simply drop in a higher- or lower-resolution redraw with the
    same row/column layout and every draw call keeps working with the same anchors.
    """
    if not os.path.exists(png_path):
        raise FileNotFoundError(png_path)
    raw = pygame.image.load(png_path)
    if pygame.display.get_surface() is not None:
        raw = raw.convert_alpha()
    if raw.get_size() != (REF_W, REF_H):
        raw = pygame.transform.smoothscale(raw, (REF_W, REF_H))
    rects = None
    if json_path is None:
        candidate = os.path.splitext(png_path)[0] + ".json"
        if os.path.exists(candidate):
            json_path = candidate
    if json_path and os.path.exists(json_path):
        try:
            with open(json_path) as fh:
                meta = json.load(fh)
            fr = meta.get("frames", {})
            if all(name in fr for row in LAYOUT for name in row):
                rects = {name: fr[name]["rect"] for row in LAYOUT for name in row}
        except Exception:
            rects = None
    frames = {}
    for r, row in enumerate(LAYOUT):
        for c, name in enumerate(row):
            if rects is not None:
                x, y, w, h = rects[name]
            else:
                x, y, w, h = c * CELL, r * CELL, CELL, CELL
            frames[name] = raw.subsurface(pygame.Rect(int(x), int(y), int(w), int(h))).copy()
    return frames


def load_sheet_from_png(asset_dir):
    """Load a previously exported atlas + JSON (lets real art replace the procedural sheet)."""
    return load_sheet_file(os.path.join(asset_dir, "spritesheet.png"),
                           os.path.join(asset_dir, "spritesheet.json"))


def get_sheet(asset_dir=None, use_png=False, sheet_path=None):
    """Build the atlas (and optionally export PNG/JSON/annotated guide).

    sheet_path : load this custom PNG (same 12x8 layout, any resolution) instead of
                 the built-in art. The image is rescaled to 64px cells automatically.
    use_png    : load assets/spritesheet.png + spritesheet.json instead of drawing
                 the procedural sprites.
    """
    global _CACHE
    if _CACHE is None:
        if not pygame.font.get_init():
            pygame.font.init()
        frames = None
        if sheet_path:
            try:
                frames = load_sheet_file(sheet_path)
                print("[isometrify] using custom spritesheet: %s" % sheet_path)
            except Exception as exc:
                print("[isometrify] could not load custom spritesheet %s (%s); falling back." % (sheet_path, exc))
                frames = None
        if frames is None and use_png and asset_dir:
            try:
                frames = load_sheet_from_png(asset_dir)
            except Exception as exc:  # missing or stale export -> fall back
                print("[isometrify] could not load PNG atlas (%s); regenerating." % exc)
                frames = None
        if frames is None:
            frames = build_sheet()
            if asset_dir:
                export_assets(frames, asset_dir)
        _CACHE = frames
    return _CACHE


def make_flash(frames):
    """White-flash variants used for hit feedback."""
    out = {}
    for name, surf in frames.items():
        f = surf.copy()
        f.fill((150, 150, 150, 0), special_flags=pygame.BLEND_RGBA_ADD)
        out[name] = f
    return out
