"""Tiny immediate-mode UI helpers shared by the HUD and overlay screens.

The chrome uses Kenney's CC0 "UI Pack" (9-sliced buttons/panels) and the
"Kenney Mini Square" font where those files are present under
``assets/kenney/``; everything falls back to flat procedural drawing if the
Kenney assets are missing.
"""

from __future__ import annotations

import os

import pygame

from settings import UI_PANEL, UI_BORDER, UI_TEXT

HERE = os.path.dirname(os.path.abspath(__file__))
KENNEY_DIR = os.path.join(HERE, "assets", "kenney")
FONT_PATH = os.path.join(KENNEY_DIR, "fonts", "Kenney Mini Square.ttf")
UI_DIR = os.path.join(KENNEY_DIR, "ui")

PANEL_REL = "Grey/button_rectangle_depth_gradient.png"
PANEL_TINTS = {
    "navy": (48, 60, 104),
    "deep": (34, 43, 78),
    "purple": (66, 44, 90),
    "slate": (56, 64, 92),
}

_FONTS = {}
_TEXTS = {}
_SCALED = {}
_DIAMONDS = {}
_SPRITES = {}
_NINE = {}
_MULT = {}


# ----------------------------------------------------------------------------
# Fonts & text
# ----------------------------------------------------------------------------
_FONT_CACHE_PATHS = {}


def _resolve_ui_font(bold=False):
    """Find a crisp, readable sans-serif UI font (cross-platform fallbacks)."""
    key = bool(bold)
    if key in _FONT_CACHE_PATHS:
        return _FONT_CACHE_PATHS[key]
    candidates = ("trebuchetms", "verdana", "dejavusans", "liberationsans", "arial")
    for name in candidates:
        path = pygame.font.match_font(name, bold=bold)
        if path:
            _FONT_CACHE_PATHS[key] = (path, True)
            return _FONT_CACHE_PATHS[key]
    if os.path.exists(FONT_PATH):
        _FONT_CACHE_PATHS[key] = (FONT_PATH, False)
        return _FONT_CACHE_PATHS[key]
    _FONT_CACHE_PATHS[key] = (None, False)
    return _FONT_CACHE_PATHS[key]


def font(size, bold=False, display=False):
    key = (size, bold, display)
    f = _FONTS.get(key)
    if f is None:
        if display and os.path.exists(FONT_PATH):
            f = pygame.font.Font(FONT_PATH, max(8, int(round(size * 0.78))))
            f.set_bold(bold)
            _FONTS[key] = f
            return f
        path, is_readable_ttf = _resolve_ui_font(bold=bold)
        if path:
            # Trebuchet MS / system sans fonts are much clearer at smaller pixel sizes
            # than the blocky Kenney Mini Square font; 0.88 keeps layout metrics crisp.
            scale = 0.88 if is_readable_ttf else 0.78
            f = pygame.font.Font(path, max(8, int(round(size * scale))))
            if bold and not is_readable_ttf:
                f.set_bold(True)
        else:
            f = pygame.font.Font(None, size)
            f.set_bold(bold)
        _FONTS[key] = f
    return f


def render_text(s, size, color, bold=False, display=False):
    key = (s, size, color, bold, display)
    img = _TEXTS.get(key)
    if img is None:
        if len(_TEXTS) > 1200:
            _TEXTS.clear()
        if not display and size <= 44:
            # Render at 2x and smoothscale down for crisp anti-aliased edges in fullscreen
            hi = font(size * 2, bold, display=False).render(s, True, color)
            w, h = hi.get_size()
            if w > 1 and h > 1:
                img = pygame.transform.smoothscale(hi, (max(1, (w + 1) // 2), max(1, (h + 1) // 2)))
            else:
                img = hi
        else:
            img = font(size, bold, display=display).render(s, True, color)
        _TEXTS[key] = img
    return img


def draw_text(surf, s, pos, size=18, color=UI_TEXT, anchor="topleft", bold=False,
              shadow=None, alpha=255, display=False):
    img = render_text(s, size, color, bold, display=display)
    rect = img.get_rect(**{anchor: (round(pos[0]), round(pos[1]))})
    if shadow is not None:
        sh = render_text(s, size, shadow, bold, display=display)
        if alpha < 255:
            sh = sh.copy()
            sh.set_alpha(alpha)
        surf.blit(sh, (rect.x + 1, rect.y + 2))
    if alpha < 255:
        img = img.copy()
        img.set_alpha(alpha)
    surf.blit(img, rect)
    return rect


def text_width(s, size, bold=False, display=False):
    return font(size, bold, display=display).size(s)[0]


# ----------------------------------------------------------------------------
# Kenney UI Pack skin (9-slice)
# ----------------------------------------------------------------------------
def ui_sprite(rel, tint=None, boost=0):
    """Load a Kenney UI Pack PNG (optionally tinted / brightened) and cache it."""
    key = (rel, tint, boost)
    img = _SPRITES.get(key)
    if img is not None:
        return img
    path = os.path.join(UI_DIR, rel)
    if not os.path.exists(path):
        return None
    img = pygame.image.load(path)
    if pygame.display.get_surface() is not None:
        img = img.convert_alpha()
    if tint is not None:
        img = img.copy()
        img.fill((tint[0], tint[1], tint[2], 255), special_flags=pygame.BLEND_RGBA_MULT)
    if boost:
        img = img.copy()
        img.fill((boost, boost, boost, 0), special_flags=pygame.BLEND_RGBA_ADD)
    _SPRITES[key] = img
    return img


def mult_sprite(sprite, color):
    """Flat-colour silhouette of a sprite (used for dark icons on bright buttons)."""
    key = (id(sprite), color)
    img = _MULT.get(key)
    if img is None:
        img = sprite.copy()
        img.fill((color[0], color[1], color[2], 255), special_flags=pygame.BLEND_RGBA_MULT)
        _MULT[key] = img
    return img


def nine_slice(src, w, h, margin=14):
    """Scale a source image to (w, h) keeping its corners intact."""
    if not isinstance(margin, (tuple, list)):
        margin = (margin, margin, margin, margin)
    ml, mt, mr, mb = margin
    key = (id(src), w, h, ml, mt, mr, mb)
    out = _NINE.get(key)
    if out is not None:
        return out
    sw, sh = src.get_size()
    ml = max(0, min(ml, sw // 2 - 1, w // 2))
    mr = max(0, min(mr, sw // 2 - 1, w - ml))
    mt = max(0, min(mt, sh // 2 - 1, h // 2))
    mb = max(0, min(mb, sh // 2 - 1, h - mt))
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    sx = (0, ml, sw - mr)
    sws = (ml, sw - ml - mr, mr)
    dx = (0, ml, w - mr)
    dws = (ml, w - ml - mr, mr)
    sy = (0, mt, sh - mb)
    shs = (mt, sh - mt - mb, mb)
    dy = (0, mt, h - mb)
    dhs = (mt, h - mt - mb, mb)
    for j in range(3):
        for i in range(3):
            if sws[i] <= 0 or shs[j] <= 0 or dws[i] <= 0 or dhs[j] <= 0:
                continue
            piece = src.subsurface(pygame.Rect(sx[i], sy[j], sws[i], shs[j]))
            if (sws[i], shs[j]) != (dws[i], dhs[j]):
                piece = pygame.transform.smoothscale(piece, (dws[i], dhs[j]))
            out.blit(piece, (dx[i], dy[j]))
    if len(_NINE) > 400:
        _NINE.clear()
        _NINE[key] = out
    else:
        _NINE[key] = out
    return out


def skin_panel(surf, rect, variant="navy", alpha=255, accent=None, accent_width=2,
               shadow=True):
    """A 9-sliced Kenney UI panel (falls back to the flat rounded rect)."""
    rect = pygame.Rect(rect)
    if shadow:
        pygame.draw.rect(surf, (0, 0, 0, 70), rect.move(0, 4), border_radius=10)
    tint = PANEL_TINTS.get(variant, PANEL_TINTS["navy"])
    src = ui_sprite(PANEL_REL, tint)
    if src is None:
        pygame.draw.rect(surf, UI_PANEL, rect, border_radius=12)
        pygame.draw.rect(surf, UI_BORDER, rect, 1, border_radius=12)
    else:
        img = nine_slice(src, rect.w, rect.h, (14, 12, 14, 18))
        if alpha < 255:
            img = img.copy()
            img.set_alpha(alpha)
        surf.blit(img, rect.topleft)
    if accent is not None:
        ac = accent if len(accent) == 4 else (accent[0], accent[1], accent[2], 255)
        if alpha < 255:
            ac = (ac[0], ac[1], ac[2], int(ac[3] * alpha / 255))
        if ac[3] > 0:
            pygame.draw.rect(surf, ac, rect.inflate(-3, -3), accent_width, border_radius=9)


def button_skin(surf, rect, color="Grey", hover=False, tint=None, margin=(18, 12, 18, 16)):
    """9-sliced Kenney button background. color in Grey/Blue/Green/Yellow/Red."""
    rect = pygame.Rect(rect)
    src = ui_sprite("%s/button_rectangle_depth_gradient.png" % color, tint, 26 if hover else 0)
    if src is None:
        fill = (46, 60, 102, 244) if hover else (32, 40, 70, 236)
        pygame.draw.rect(surf, fill, rect, border_radius=9)
        pygame.draw.rect(surf, UI_BORDER, rect, 1, border_radius=9)
        return
    surf.blit(nine_slice(src, rect.w, rect.h, margin), rect.topleft)


def slot_skin(surf, rect, state="normal"):
    """Kenney square button used as a hotbar slot frame."""
    rect = pygame.Rect(rect)
    if state == "selected":
        rel, tint = "Blue/button_square_depth_gradient.png", (66, 88, 146)
    elif state == "hover":
        rel, tint = "Grey/button_square_depth_gradient.png", (60, 76, 128)
    elif state == "dim":
        rel, tint = "Grey/button_square_depth_flat.png", (28, 34, 60)
    else:
        rel, tint = "Grey/button_square_depth_flat.png", (36, 46, 82)
    src = ui_sprite(rel, tint)
    if src is None:
        return False
    surf.blit(nine_slice(src, rect.w, rect.h, (12, 10, 12, 16)), rect.topleft)
    return True


def panel(surf, rect, radius=12, fill=UI_PANEL, border=UI_BORDER, width=1,
          shadow=True, shadow_alpha=110):
    """Plain rounded rect panel (kept as a fallback / for custom translucent boxes)."""
    rect = pygame.Rect(rect)
    if shadow:
        sh = rect.move(0, 4)
        pygame.draw.rect(surf, (0, 0, 0, shadow_alpha), sh, border_radius=radius)
    if fill is not None:
        pygame.draw.rect(surf, fill, rect, border_radius=radius)
    if border is not None and width > 0:
        pygame.draw.rect(surf, border, rect, width, border_radius=radius)


def bar(surf, rect, frac, color, bg=(9, 13, 26, 215), radius=None, border=None):
    rect = pygame.Rect(rect)
    r = rect.h // 2 if radius is None else radius
    pygame.draw.rect(surf, bg, rect, border_radius=r)
    frac = max(0.0, min(1.0, frac))
    fw = int(rect.w * frac)
    if fw > 0:
        fw = max(fw, min(rect.h, rect.w))
        fr = pygame.Rect(rect.x, rect.y, fw, rect.h)
        pygame.draw.rect(surf, color, fr, border_radius=min(r, fw // 2))
        if fw > 8:
            hi = tuple(min(255, c + 46) for c in color[:3])
            pygame.draw.rect(surf, hi, (fr.x + 3, fr.y + 2, max(1, fw - 6), max(1, rect.h // 3)),
                             border_radius=min(r, 3))
    if border is not None:
        pygame.draw.rect(surf, border, rect, 1, border_radius=r)


def scaled_sprite(sprite, size):
    key = (id(sprite), size)
    img = _SCALED.get(key)
    if img is None:
        img = pygame.transform.smoothscale(sprite, (size, size))
        _SCALED[key] = img
    return img


def draw_sprite(surf, sprite, center, size=None, alpha=255):
    img = sprite if size is None else scaled_sprite(sprite, size)
    if alpha < 255:
        img = img.copy()
        img.set_alpha(alpha)
    rect = img.get_rect(center=(round(center[0]), round(center[1])))
    surf.blit(img, rect)
    return rect


def iso_diamond(size=64, fill=(255, 192, 84, 70), line=(255, 192, 84, 255), width=2):
    """Cached translucent diamond used for tile highlights (64x32 footprint)."""
    key = (size, fill, line, width)
    surf = _DIAMONDS.get(key)
    if surf is None:
        w = size
        h = size // 2
        surf = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)
        pts = [(w // 2 + 2, 2), (w + 1, h // 2 + 2), (w // 2 + 2, h + 1), (3, h // 2 + 2)]
        if fill:
            pygame.draw.polygon(surf, fill, pts)
        if line:
            pygame.draw.polygon(surf, line, pts, width)
        _DIAMONDS[key] = surf
    return surf


def draw_diamond_tile(surf, screen_pos, fill=(255, 192, 84, 70), line=(255, 192, 84, 255), width=2):
    img = iso_diamond(64, fill, line, width)
    surf.blit(img, (round(screen_pos[0]) - 34, round(screen_pos[1]) - 18))
