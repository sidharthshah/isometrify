#!/usr/bin/env python3
"""Render screenshots/11_island_variety.png — a 3x2 gallery of procedural islands.

Picks one seed per shape archetype (classic / oval / lobed / clover / islets) plus a
bonus seed, renders each island's terrain, props and camp from the built-in atlas and
labels it with its seed, archetype, landmark and node layout.

    python3 tools/make_variety_sheet.py
"""
from __future__ import annotations

import argparse
import os
import random
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from settings import WORLD_SIZE, WATER  # noqa: E402
from world import World  # noqa: E402
from spritesheet import build_sheet, load_sheet_file  # noqa: E402

TILE_W, TILE_H = 64, 32


def pick_seeds(count=6):
    wanted = ["classic", "oval", "lobed", "clover", "islets"]
    found = {}
    landmarks_seen = {}
    for seed in range(400):
        w = World(WORLD_SIZE, random.Random(seed))
        if w.archetype in wanted and w.archetype not in found:
            found[w.archetype] = seed
        if len(found) == len(wanted):
            break
    seeds = [found[k] for k in wanted]
    # add a 6th seed with a distinctive landmark different from the first five
    used_lm = {World(WORLD_SIZE, random.Random(s)).landmark for s in seeds}
    for seed in range(400):
        if seed in seeds:
            continue
        w = World(WORLD_SIZE, random.Random(seed))
        if w.landmark not in used_lm:
            seeds.append(seed)
            break
    return seeds[:count]


def render_island(world, frames):
    n = world.size
    ox = (n - 1) * 32 + 80
    oy = 96
    w = 2 * (n - 1) * 32 + 160
    h = (2 * (n - 1) + 1) * 16 + 190
    surf = pygame.Surface((w, h), pygame.SRCALPHA)

    def center(x, y):
        return (ox + (x - y) * 32, oy + (x + y + 1) * 16)

    for y in range(n):
        for x in range(n):
            sx, sy = center(x, y)
            name = world.tile_sprite(x, y, 0.0)
            surf.blit(frames[name], (round(sx - 32), round(sy - 48)))
    items = [(p["x"] + p["y"] + 1.0, 0, "prop", p) for p in world.props]
    items.append((world.core[0] + world.core[1] + 1.0, 1, "core", None))
    items.sort(key=lambda it: (it[0], it[1]))
    for _, _, kind, obj in items:
        if kind == "prop":
            sx, sy = center(obj["x"], obj["y"])
            surf.blit(frames[obj["sprite"]], (round(sx - 32), round(sy - 48)))
        else:
            sx, sy = center(world.core[0], world.core[1])
            surf.blit(frames["bld_camp"], (round(sx - 32), round(sy - 48)))
    # add a subtle cool rim so islets/coast pop on the panel background
    bbox = surf.get_bounding_rect()
    return surf.subsurface(bbox).copy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", default=None, help="custom spritesheet PNG (e.g. assets/spritesheet_new.png)")
    args = ap.parse_args()
    pygame.init()
    pygame.display.set_mode((64, 64))
    frames = load_sheet_file(args.sheet) if args.sheet else build_sheet()
    seeds = pick_seeds()
    panels = []
    for seed in seeds:
        w = World(WORLD_SIZE, random.Random(seed))
        img = render_island(w, frames)
        panels.append((seed, w, img))

    pw, ph = 600, 392
    cols, rows = 3, 2
    pad = 10
    margin = 18
    W = cols * pw + (cols - 1) * pad + margin * 2
    H = rows * ph + (rows - 1) * pad + margin * 2
    sheet = pygame.Surface((W, H))
    sheet.fill((16, 20, 36))
    font_path = os.path.join(ROOT, "assets", "kenney", "fonts", "Kenney Mini Square.ttf")
    f_title = pygame.font.Font(font_path, 27) if os.path.exists(font_path) else pygame.font.Font(None, 30)
    f_sub = pygame.font.Font(font_path, 18) if os.path.exists(font_path) else pygame.font.Font(None, 20)
    f_num = pygame.font.Font(font_path, 22) if os.path.exists(font_path) else pygame.font.Font(None, 24)

    for i, (seed, w, img) in enumerate(panels):
        col, row = i % cols, i // cols
        px = margin + col * (pw + pad)
        py = margin + row * (ph + pad)
        panel = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(panel, (26, 32, 54, 255), (0, 0, pw, ph), border_radius=16)
        # fit island into the panel above the label strip
        max_w, max_h = pw - 34, ph - 78
        k = min(max_w / img.get_width(), max_h / img.get_height())
        scaled = pygame.transform.smoothscale(img, (max(1, int(img.get_width() * k)), max(1, int(img.get_height() * k))))
        r = scaled.get_rect(center=(pw // 2, 12 + max_h // 2))
        panel.blit(scaled, r)
        pygame.draw.rect(panel, (72, 90, 138), (0, 0, pw, ph), 1, border_radius=16)
        panel.blit(f_title.render("SEED %d" % seed, True, (255, 192, 84)), (18, ph - 60))
        desc = "%s  ·  %s  ·  %s nodes" % (w.archetype.upper(), w.landmark.replace("_", " ").upper(),
                                            w.node_layout.upper())
        panel.blit(f_sub.render(desc, True, (164, 180, 214)), (18, ph - 32))
        # mini stats right aligned
        stats = "PORTALS %d  NODES %d  BOT %s" % (len(w.portals), len(w.nodes),
                                                  {1: "1 TRY", 2: "2 TRIES"}.get(w.attempts, "%d TRIES" % w.attempts))
        sw = f_num.size(stats)[0]
        panel.blit(f_num.render(stats, True, (110, 132, 176)), (pw - sw - 18, ph - 50))
        sheet.blit(panel, (px, py))

    out = os.path.join(ROOT, "screenshots", "11_island_variety.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    pygame.image.save(sheet, out)
    print("saved", out, sheet.get_size())
    for seed, w, _ in panels:
        print("  seed %-4d %-8s / %-12s / %s" % (seed, w.archetype, w.landmark, w.node_layout))


if __name__ == "__main__":
    main()
