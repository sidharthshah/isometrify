#!/usr/bin/env python3
"""ISOMETRIFY - Crystal Defense.

Run with:   python3 main.py
Options:    --level N     start on level N (1..24)
            --seed N      deterministic island
            --sheet PNG   use a custom 12x8 spritesheet image (any resolution)
            --no-assets   skip writing assets/spritesheet*.png|json
            --use-png     load assets/spritesheet.png + spritesheet.json
"""

from __future__ import annotations

import argparse
import os
import sys

import pygame

from settings import WIDTH, HEIGHT, FPS, TITLE
from game import Game

HERE = os.path.dirname(os.path.abspath(__file__))


def _make_app_icon(sheet):
    """Build a crisp 128x128 ISOMETRIFY window/dock icon (island tile + crystal + glow)."""
    size = 128
    icon = pygame.Surface((size, size), pygame.SRCALPHA)
    # rounded dark navy badge with cyan accent border
    pygame.draw.rect(icon, (18, 24, 46), (4, 4, size - 8, size - 8), border_radius=26)
    pygame.draw.rect(icon, (92, 186, 232), (4, 4, size - 8, size - 8), width=4, border_radius=26)
    # isometric grass + sand bevel island block
    cx, cy = size // 2, 84
    pygame.draw.polygon(icon, (166, 134, 86), [(cx - 40, cy - 2), (cx, cy + 18), (cx, cy + 28), (cx - 40, cy + 8)])
    pygame.draw.polygon(icon, (132, 104, 64), [(cx + 40, cy - 2), (cx, cy + 18), (cx, cy + 28), (cx + 40, cy + 8)])
    pygame.draw.polygon(icon, (108, 192, 92), [(cx, cy - 22), (cx + 40, cy - 2), (cx, cy + 18), (cx - 40, cy - 2)])
    # soft layered cyan glow halo
    glow = pygame.Surface((size, size), pygame.SRCALPHA)
    for rad, alpha in ((42, 14), (32, 22), (22, 30), (14, 38)):
        pygame.draw.circle(glow, (102, 232, 255, alpha), (cx, 58), rad)
    icon.blit(glow, (0, 0))
    # crisp crystal node sprite (subsurface clears any top-edge margin pixel)
    spr_name = "prop_crystal_4" if "prop_crystal_4" in sheet else "icon_crystal"
    if spr_name in sheet:
        raw = sheet[spr_name].subsurface((0, 6, 64, 58)).copy()
        spr = pygame.transform.smoothscale(raw, (88, 80))
        icon.blit(spr, spr.get_rect(center=(cx, 57)))
    return icon


def main(argv=None):
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--mode", choices=("campaign", "blitz"), default="campaign",
                        help="game mode (campaign or blitz)")
    parser.add_argument("--level", type=int, default=None, help="campaign level number (1..24)")
    parser.add_argument("--blitz-diff", choices=("easy", "medium", "hard"), default="easy",
                        help="blitz difficulty preset")
    parser.add_argument("--seed", type=int, default=None, help="world seed")
    parser.add_argument("--debug", action="store_true",
                        help="show FPS and performance debug overlay (toggle with F3)")
    parser.add_argument("--windowed", action="store_true",
                        help="start in windowed mode instead of fullscreen")
    parser.add_argument("--no-assets", action="store_true",
                        help="do not export assets/spritesheet*.png|json at boot")
    parser.add_argument("--use-png", action="store_true",
                        help="load assets/spritesheet.png + .json instead of drawing sprites in code")
    parser.add_argument("--sheet", default=None, metavar="PNG",
                        help="use a custom 12x8 spritesheet image (any resolution) instead of the built-in atlas")
    args = parser.parse_args(argv)

    os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "best")
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    flags = 0 if args.windowed else (pygame.FULLSCREEN | pygame.SCALED)
    screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
    pygame.display.set_caption(TITLE)
    clock = pygame.time.Clock()

    asset_dir = None if args.no_assets else os.path.join(HERE, "assets")
    game = Game(screen, seed=args.seed, asset_dir=asset_dir, use_png=args.use_png,
                sheet_path=args.sheet, level=args.level, mode=args.mode,
                blitz_diff=args.blitz_diff, debug=args.debug)
    if args.mode == "blitz":
        game.start_blitz(args.blitz_diff, seed=args.seed)
    elif args.level is not None:
        game.start_run()
    try:
        app_icon = _make_app_icon(game.sheet)
        pygame.display.set_icon(pygame.transform.smoothscale(app_icon, (64, 64)))
        if asset_dir:
            pygame.image.save(app_icon, os.path.join(asset_dir, "app_icon.png"))
    except Exception:
        pass

    while game.running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                game.running = False
            else:
                game.handle_event(ev)
        game.update(dt)
        game.draw()
        pygame.display.flip()

    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
