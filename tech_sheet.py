"""Secondary spritesheet (12x5, 64x64 cells) for Tech Tree towers, icons & new slimes.

Exports:
    assets/spritesheet_tech.png            raw 12 x 5 atlas (768 x 320, alpha)
    assets/spritesheet_tech.json           frame rects, anchors, animation groups
    assets/spritesheet_tech_annotated.png  labelled designer sheet with anchor marks

Anchor convention matches the main spritesheet:
    * upright buildings & slimes: (32, 48)
    * HUD icons:                  (32, 32)
"""

from __future__ import annotations

import json
import math
import os

import pygame

CELL = 64
TECH_COLS = 12
TECH_ROWS = 5
SS = 2  # 2x supersample for crisp anti-aliased silhouettes

TECH_LAYOUT: list[tuple[int, int, str, str]] = [
    # Row 0: Tech towers (Arc Spire, Crystal Drill, Stone Wall, Laser Obelisk)
    (0, 0, "bld_tesla_1", "building"),
    (0, 1, "bld_tesla_2", "building"),
    (0, 2, "bld_tesla_3", "building"),
    (0, 3, "bld_harvester_1", "building"),
    (0, 4, "bld_harvester_2", "building"),
    (0, 5, "bld_harvester_3", "building"),
    (0, 6, "bld_wall_1", "building"),
    (0, 7, "bld_wall_2", "building"),
    (0, 8, "bld_wall_3", "building"),
    (0, 9, "bld_laser_1", "building"),
    (0, 10, "bld_laser_2", "building"),
    (0, 11, "bld_laser_3", "building"),
    # Row 1: Flame Trap + HUD icons
    (1, 0, "bld_trap_1", "building"),
    (1, 1, "bld_trap_2", "building"),
    (1, 2, "bld_trap_3", "building"),
    (1, 3, "icon_tesla", "icon"),
    (1, 4, "icon_harvester", "icon"),
    (1, 5, "icon_wall", "icon"),
    (1, 6, "icon_laser", "icon"),
    (1, 7, "icon_trap", "icon"),
    (1, 8, "icon_essence", "icon"),
    # Row 2: Healer, Armored, Splitter slimes (4-frame hop cycles)
    *((2, i, f"slime_healer_{i}", "enemy") for i in range(4)),
    *((2, 4 + i, f"slime_armored_{i}", "enemy") for i in range(4)),
    *((2, 8 + i, f"slime_splitter_{i}", "enemy") for i in range(4)),
    # Row 3: Mini, Shield, Warden slimes
    *((3, i, f"slime_mini_{i}", "enemy") for i in range(4)),
    *((3, 4 + i, f"slime_shield_{i}", "enemy") for i in range(4)),
    *((3, 8 + i, f"slime_warden_{i}", "enemy") for i in range(4)),
    # Row 4: Siege Bomber, Slime Overlord
    *((4, i, f"slime_bomber_{i}", "enemy") for i in range(4)),
    *((4, 4 + i, f"slime_overlord_{i}", "enemy") for i in range(4)),
]

TECH_ANIMATIONS = {
    k: [f"{k}_{i}" for i in range(4)]
    for k in (
        "slime_healer", "slime_armored", "slime_splitter", "slime_mini",
        "slime_shield", "slime_warden", "slime_bomber", "slime_overlord",
    )
}


def _canvas():
    return pygame.Surface((CELL * SS, CELL * SS), pygame.SRCALPHA)


def _finish(surf):
    return pygame.transform.smoothscale(surf, (CELL, CELL))


def _shadow(s, cx, cy, rx, ry, alpha=70):
    pygame.draw.ellipse(s, (10, 16, 28, alpha), (cx - rx, cy - ry, rx * 2, ry * 2))


def _iso_box(s, cx, base_y, hw, hh, h, top_c, left_c, right_c):
    top = [(cx, base_y - hh * 2 - h), (cx + hw, base_y - hh - h), (cx, base_y - h), (cx - hw, base_y - hh - h)]
    left = [(cx - hw, base_y - hh), (cx, base_y), (cx, base_y - h), (cx - hw, base_y - hh - h)]
    right = [(cx + hw, base_y - hh), (cx, base_y), (cx, base_y - h), (cx + hw, base_y - hh - h)]
    pygame.draw.polygon(s, left_c, left)
    pygame.draw.polygon(s, right_c, right)
    pygame.draw.polygon(s, top_c, top)


# ----------------------------------------------------------------- buildings
def _draw_tesla(lvl):
    s = _canvas()
    cx, cy = 32 * SS, 48 * SS
    _shadow(s, cx, cy, 20 * SS, 10 * SS, 82)
    _iso_box(s, cx, cy + 2, 18 * SS, 9 * SS, 8 * SS, (112, 130, 174), (72, 86, 126), (52, 62, 96))
    h = (16 + lvl * 5) * SS
    pygame.draw.rect(s, (86, 114, 178), (cx - 7 * SS, cy - 4 * SS - h, 14 * SS, h), border_radius=4)
    pygame.draw.rect(s, (132, 170, 232), (cx - 7 * SS, cy - 4 * SS - h, 6 * SS, h), border_radius=3)
    # coil rings
    for i in range(lvl + 1):
        ry = cy - 10 * SS - i * 7 * SS
        rw = (12 + (i == lvl) * 2) * SS
        pygame.draw.ellipse(s, (96, 224, 255), (cx - rw, ry - 4 * SS, rw * 2, 8 * SS), 3 * SS // 2)
    # glowing orb on top
    oy = cy - 8 * SS - h
    pygame.draw.circle(s, (92, 226, 255, 110), (cx, oy), (10 + lvl) * SS)
    pygame.draw.circle(s, (124, 236, 255), (cx, oy), (6 + lvl) * SS)
    pygame.draw.circle(s, (240, 252, 255), (cx - 2 * SS, oy - 2 * SS), 3 * SS)
    return _finish(s)


def _draw_harvester(lvl):
    s = _canvas()
    cx, cy = 32 * SS, 48 * SS
    _shadow(s, cx, cy, 20 * SS, 10 * SS, 82)
    _iso_box(s, cx, cy + 2, 19 * SS, 9 * SS, (10 + lvl * 2) * SS, (198, 166, 98), (144, 112, 62), (108, 82, 46))
    # metal legs
    for dx in (-11, 11):
        pygame.draw.line(s, (86, 102, 128), (cx + dx * SS, cy - 4 * SS), (cx + dx * 0.55 * SS, cy - (26 + lvl * 3) * SS), 4 * SS // 2)
    # spinning crystal core
    cy_c = cy - (22 + lvl * 3) * SS
    r = (9 + lvl * 2) * SS
    pts = [(cx, cy_c - r), (cx + r * 0.72, cy_c), (cx, cy_c + r), (cx - r * 0.72, cy_c)]
    pygame.draw.polygon(s, (78, 224, 252), pts)
    pygame.draw.polygon(s, (190, 248, 255), [(cx, cy_c - r), (cx, cy_c + r), (cx - r * 0.72, cy_c)])
    pygame.draw.circle(s, (255, 224, 118), (cx, cy_c), 3 * SS)
    return _finish(s)


def _draw_wall(lvl):
    s = _canvas()
    cx, cy = 32 * SS, 48 * SS
    _shadow(s, cx, cy + 2, 24 * SS, 12 * SS, 76)
    h = (12 + lvl * 5) * SS
    top_c = [(164, 174, 192), (186, 198, 218), (208, 218, 236)][lvl - 1]
    left_c = [(110, 120, 140), (126, 138, 160), (142, 156, 178)][lvl - 1]
    right_c = [(82, 92, 112), (96, 108, 130), (110, 124, 148)][lvl - 1]
    _iso_box(s, cx, cy + 2, 22 * SS, 11 * SS, h, top_c, left_c, right_c)
    # subtle stone brick line
    pygame.draw.line(s, (66, 76, 98), (cx - 21 * SS, cy - 10 * SS - h // 2), (cx, cy - h // 2), 2)
    pygame.draw.line(s, (56, 66, 86), (cx + 21 * SS, cy - 10 * SS - h // 2), (cx, cy - h // 2), 2)
    if lvl >= 2:
        pygame.draw.line(s, (232, 240, 255), (cx - 22 * SS, cy - 9 * SS - h), (cx, cy + 2 - h), 3)
        pygame.draw.line(s, (232, 240, 255), (cx + 22 * SS, cy - 9 * SS - h), (cx, cy + 2 - h), 3)
    if lvl == 3:
        gem = [(cx, cy - 16 * SS - h), (cx + 6 * SS, cy - 11 * SS - h), (cx, cy - 6 * SS - h), (cx - 6 * SS, cy - 11 * SS - h)]
        pygame.draw.polygon(s, (255, 206, 92), gem)
    return _finish(s)


def _draw_laser(lvl):
    s = _canvas()
    cx, cy = 32 * SS, 48 * SS
    _shadow(s, cx, cy, 20 * SS, 10 * SS, 82)
    _iso_box(s, cx, cy + 2, 18 * SS, 9 * SS, 8 * SS, (124, 92, 134), (82, 56, 94), (58, 38, 70))
    h = (26 + lvl * 5) * SS
    # tapered obelisk body
    left = [(cx - 10 * SS, cy - 4 * SS), (cx, cy + 2 - 2 * SS), (cx, cy - 4 * SS - h), (cx - 5 * SS, cy - 4 * SS - h)]
    right = [(cx + 10 * SS, cy - 4 * SS), (cx, cy + 2 - 2 * SS), (cx, cy - 4 * SS - h), (cx + 5 * SS, cy - 4 * SS - h)]
    pygame.draw.polygon(s, (152, 86, 152), left)
    pygame.draw.polygon(s, (108, 56, 118), right)
    # glowing beam eye at apex
    ey = cy - 4 * SS - h
    pygame.draw.circle(s, (255, 92, 178, 120), (cx, ey), (9 + lvl) * SS)
    pygame.draw.circle(s, (255, 112, 188), (cx, ey), (5 + lvl) * SS)
    pygame.draw.circle(s, (255, 240, 250), (cx - SS, ey - SS), 2 * SS)
    return _finish(s)


def _draw_trap(lvl):
    s = _canvas()
    cx, cy = 32 * SS, 46 * SS
    pts = [(cx, cy - 13 * SS), (cx + 26 * SS, cy), (cx, cy + 13 * SS), (cx - 26 * SS, cy)]
    inner = [(cx, cy - 9 * SS), (cx + 18 * SS, cy), (cx, cy + 9 * SS), (cx - 18 * SS, cy)]
    pygame.draw.polygon(s, (78, 46, 36), pts)
    pygame.draw.polygon(s, (132, 72, 48), inner)
    col = [(255, 176, 62), (255, 134, 48), (255, 94, 68)][lvl - 1]
    for i in range(lvl + 1):
        ang = i * math.tau / (lvl + 1)
        fx = cx + math.cos(ang) * (6 if lvl > 1 else 0) * SS
        fy = cy + math.sin(ang) * (3 if lvl > 1 else 0) * SS
        pygame.draw.circle(s, col, (int(fx), int(fy)), (5 + (i == 0) * 2) * SS)
        pygame.draw.circle(s, (255, 240, 160), (int(fx), int(fy - SS)), 3 * SS)
    return _finish(s)


# --------------------------------------------------------------------- icons
def _icon_glow(s, color):
    cx = cy = 32 * SS
    pygame.draw.circle(s, (*color, 44), (cx, cy), 24 * SS)


def _draw_icon(name):
    s = _canvas()
    cx = cy = 32 * SS
    if name == "icon_tesla":
        _icon_glow(s, (108, 226, 255))
        pygame.draw.lines(s, (96, 228, 255), False, [(cx + 4 * SS, 10 * SS), (cx - 10 * SS, 34 * SS), (cx + 2 * SS, 34 * SS), (cx - 6 * SS, 54 * SS)], 6 * SS // 2 + 2)
        pygame.draw.lines(s, (240, 252, 255), False, [(cx + 4 * SS, 12 * SS), (cx - 7 * SS, 33 * SS), (cx + 2 * SS, 33 * SS), (cx - 5 * SS, 52 * SS)], 2 * SS)
    elif name == "icon_harvester":
        _icon_glow(s, (112, 238, 255))
        pts = [(cx, 10 * SS), (cx + 15 * SS, cy), (cx, 54 * SS), (cx - 15 * SS, cy)]
        pygame.draw.polygon(s, (82, 226, 252), pts)
        pygame.draw.polygon(s, (206, 252, 255), [(cx, 10 * SS), (cx, 54 * SS), (cx - 15 * SS, cy)])
        pygame.draw.circle(s, (255, 214, 92), (cx, cy), 17 * SS, 2 * SS)
    elif name == "icon_wall":
        _icon_glow(s, (186, 198, 220))
        _iso_box(s, cx, 50 * SS, 20 * SS, 10 * SS, 18 * SS, (204, 214, 232), (128, 138, 160), (96, 106, 128))
    elif name == "icon_laser":
        _icon_glow(s, (255, 102, 188))
        pygame.draw.line(s, (255, 92, 178), (cx, 10 * SS), (cx, 54 * SS), 7 * SS // 2 + 2)
        pygame.draw.line(s, (255, 240, 250), (cx, 10 * SS), (cx, 54 * SS), 2 * SS)
        pygame.draw.circle(s, (255, 118, 196), (cx, 18 * SS), 8 * SS)
        pygame.draw.circle(s, (255, 248, 252), (cx, 18 * SS), 4 * SS)
    elif name == "icon_trap":
        _icon_glow(s, (255, 138, 56))
        flame = [(cx, 10 * SS), (cx + 14 * SS, 36 * SS), (cx, 52 * SS), (cx - 14 * SS, 36 * SS)]
        pygame.draw.polygon(s, (255, 124, 52), flame)
        inner = [(cx, 22 * SS), (cx + 8 * SS, 38 * SS), (cx, 48 * SS), (cx - 8 * SS, 38 * SS)]
        pygame.draw.polygon(s, (255, 226, 118), inner)
    elif name == "icon_essence":
        _icon_glow(s, (214, 124, 255))
        pygame.draw.circle(s, (196, 102, 255), (cx, cy), 17 * SS)
        pygame.draw.circle(s, (238, 196, 255), (cx - 5 * SS, cy - 5 * SS), 7 * SS)
        pygame.draw.circle(s, (255, 255, 255), (cx - 7 * SS, cy - 7 * SS), 3 * SS)
    return _finish(s)


# -------------------------------------------------------------------- slimes
def _draw_slime(base, dark, light, frame, radius=16, y_off=0, badge=None, crown=False, shield=False):
    s = _canvas()
    cx = 32 * SS
    cy = (48 + y_off) * SS
    squash = (1.0, 1.12, 0.90, 1.06)[frame % 4]
    stretch = (1.0, 0.88, 1.14, 0.94)[frame % 4]
    rx = int(radius * squash * SS)
    ry = int(radius * 0.84 * stretch * SS)
    _shadow(s, cx, 48 * SS, int(rx * 0.9), int(ry * 0.36), 66)
    body = pygame.Rect(cx - rx, cy - ry * 2 + 4 * SS, rx * 2, ry * 2)
    pygame.draw.ellipse(s, dark, body)
    inner = body.inflate(-2 * SS, -3 * SS).move(0, -1 * SS)
    pygame.draw.ellipse(s, base, inner)
    # highlight
    pygame.draw.ellipse(s, light, (cx - int(rx * 0.56), body.y + int(ry * 0.25), int(rx * 0.45), int(ry * 0.28)))
    # eyes
    ey = body.y + int(ry * 1.05)
    ex = max(4 * SS, int(rx * 0.35))
    er = max(2 * SS, int(radius * 0.16 * SS))
    pygame.draw.circle(s, (24, 30, 48), (cx - ex, ey), er)
    pygame.draw.circle(s, (24, 30, 48), (cx + ex, ey), er)
    pygame.draw.circle(s, (255, 255, 255), (cx - ex - SS, ey - SS), max(1, er // 2))
    pygame.draw.circle(s, (255, 255, 255), (cx + ex - SS, ey - SS), max(1, er // 2))

    if badge == "healer":
        bx, by = cx, body.y - 3 * SS
        pygame.draw.rect(s, (255, 255, 255), (bx - 2 * SS, by - 5 * SS, 4 * SS, 10 * SS), border_radius=2)
        pygame.draw.rect(s, (255, 255, 255), (bx - 5 * SS, by - 2 * SS, 10 * SS, 4 * SS), border_radius=2)
    elif badge == "armored":
        pygame.draw.ellipse(s, (226, 238, 252), body.inflate(2, 2), 2 * SS)
    elif badge == "splitter":
        pygame.draw.circle(s, (255, 252, 200), (cx - 4 * SS, body.y + int(ry * 0.55)), 2 * SS)
        pygame.draw.circle(s, (255, 252, 200), (cx + 4 * SS, body.y + int(ry * 0.55)), 2 * SS)
    elif badge == "warden":
        pygame.draw.ellipse(s, (228, 192, 255), body.inflate(4, 4), 2 * SS)
    elif badge == "bomber":
        pygame.draw.line(s, (92, 56, 36), (cx, body.y), (cx + 3 * SS, body.y - 6 * SS), 2 * SS)
        pygame.draw.circle(s, (255, 232, 118), (cx + 3 * SS, body.y - 7 * SS), (3 + (frame % 2)) * SS)
    if crown:
        by = body.y + 3 * SS
        pts = [(cx - 10 * SS, by), (cx - 10 * SS, by - 9 * SS), (cx - 4 * SS, by - 4 * SS),
               (cx, by - 12 * SS), (cx + 4 * SS, by - 4 * SS), (cx + 10 * SS, by - 9 * SS), (cx + 10 * SS, by)]
        pygame.draw.polygon(s, (255, 208, 72), pts)
    if shield:
        pygame.draw.ellipse(s, (124, 234, 255, 210), body.inflate(8 * SS, 8 * SS), 2 * SS)
    return _finish(s)


def build_tech_sheet() -> dict[str, pygame.Surface]:
    frames: dict[str, pygame.Surface] = {}
    for lvl in range(1, 4):
        frames[f"bld_tesla_{lvl}"] = _draw_tesla(lvl)
        frames[f"bld_harvester_{lvl}"] = _draw_harvester(lvl)
        frames[f"bld_wall_{lvl}"] = _draw_wall(lvl)
        frames[f"bld_laser_{lvl}"] = _draw_laser(lvl)
        frames[f"bld_trap_{lvl}"] = _draw_trap(lvl)
    for ic in ("icon_tesla", "icon_harvester", "icon_wall", "icon_laser", "icon_trap", "icon_essence"):
        frames[ic] = _draw_icon(ic)
    for i in range(4):
        frames[f"slime_healer_{i}"] = _draw_slime((74, 232, 184), (40, 166, 128), (180, 255, 230), i, 14, badge="healer")
        frames[f"slime_armored_{i}"] = _draw_slime((162, 178, 200), (96, 110, 132), (222, 236, 250), i, 16, badge="armored")
        frames[f"slime_splitter_{i}"] = _draw_slime((228, 224, 78), (166, 152, 32), (255, 252, 162), i, 15, badge="splitter")
        frames[f"slime_mini_{i}"] = _draw_slime((208, 232, 92), (144, 170, 42), (242, 255, 176), i, 9)
        frames[f"slime_shield_{i}"] = _draw_slime((92, 206, 255), (42, 130, 198), (196, 240, 255), i, 14, shield=True)
        frames[f"slime_warden_{i}"] = _draw_slime((186, 120, 255), (118, 60, 190), (232, 198, 255), i, 16, badge="warden")
        frames[f"slime_bomber_{i}"] = _draw_slime((255, 96, 84), (178, 42, 34), (255, 190, 150), i, 15, badge="bomber")
        frames[f"slime_overlord_{i}"] = _draw_slime((255, 86, 164), (172, 32, 102), (255, 186, 222), i, 21, crown=True, badge="warden")
    return frames


def export_tech_assets(frames: dict[str, pygame.Surface], asset_dir: str) -> None:
    os.makedirs(asset_dir, exist_ok=True)
    atlas = pygame.Surface((TECH_COLS * CELL, TECH_ROWS * CELL), pygame.SRCALPHA)
    meta = {
        "meta": {
            "cell": CELL, "cols": TECH_COLS, "rows": TECH_ROWS,
            "anchors": {"upright": [32, 48], "centre": [32, 32]},
        },
        "frames": {},
        "animations": TECH_ANIMATIONS,
    }
    for row, col, name, cat in TECH_LAYOUT:
        img = frames[name]
        x, y = col * CELL, row * CELL
        atlas.blit(img, (x, y))
        anchor = [32, 32] if cat == "icon" else [32, 48]
        meta["frames"][name] = {"row": row, "col": col, "rect": [x, y, CELL, CELL], "anchor": anchor, "category": cat}

    png_path = os.path.join(asset_dir, "spritesheet_tech.png")
    json_path = os.path.join(asset_dir, "spritesheet_tech.json")
    pygame.image.save(atlas, png_path)
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)

    # Annotated designer reference sheet
    pad_l, pad_t = 34, 28
    cw, ch = CELL + 8, CELL + 18
    ann = pygame.Surface((pad_l + TECH_COLS * cw + 12, pad_t + TECH_ROWS * ch + 12))
    ann.fill((18, 22, 38))
    if not pygame.font.get_init():
        pygame.font.init()
    f = pygame.font.Font(None, 15)
    for row, col, name, cat in TECH_LAYOUT:
        ox = pad_l + col * cw
        oy = pad_t + row * ch
        pygame.draw.rect(ann, (34, 42, 68), (ox, oy, CELL, CELL), border_radius=4)
        ann.blit(frames[name], (ox, oy))
        ax, ay = (32, 32) if cat == "icon" else (32, 48)
        pygame.draw.line(ann, (255, 192, 84), (ox + ax - 4, oy + ay), (ox + ax + 4, oy + ay), 1)
        pygame.draw.line(ann, (255, 192, 84), (ox + ax, oy + ay - 4), (ox + ax, oy + ay + 4), 1)
        short = name.replace("slime_", "").replace("bld_", "").replace("icon_", "i:")
        lbl = f.render(short, True, (210, 220, 245))
        ann.blit(lbl, (ox + 2, oy + CELL + 2))
    pygame.image.save(ann, os.path.join(asset_dir, "spritesheet_tech_annotated.png"))


def load_tech_sheet(path: str) -> dict[str, pygame.Surface]:
    """Load assets/spritesheet_tech.png (any multiple of 12x5) using matching JSON if present."""
    if not os.path.exists(path):
        return {}
    raw = pygame.image.load(path)
    if pygame.display.get_surface() is not None:
        raw = raw.convert_alpha()
    expected = (TECH_COLS * CELL, TECH_ROWS * CELL)
    if raw.get_size() != expected:
        raw = pygame.transform.smoothscale(raw, expected)
    json_path = os.path.splitext(path)[0] + ".json"
    frames: dict[str, pygame.Surface] = {}
    if os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as fh:
            meta = json.load(fh)
        for name, info in meta.get("frames", {}).items():
            x, y, w, h = info["rect"]
            frames[name] = raw.subsurface(pygame.Rect(x, y, w, h)).copy()
    else:
        for row, col, name, _cat in TECH_LAYOUT:
            frames[name] = raw.subsurface(pygame.Rect(col * CELL, row * CELL, CELL, CELL)).copy()
    return frames
