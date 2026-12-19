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
    parser.add_argument("--no-assets", action="store_true",
                        help="do not export assets/spritesheet*.png|json at boot")
    parser.add_argument("--use-png", action="store_true",
                        help="load assets/spritesheet.png + .json instead of drawing sprites in code")
    parser.add_argument("--sheet", default=None, metavar="PNG",
                        help="use a custom 12x8 spritesheet image (any resolution) instead of the built-in atlas")
    args = parser.parse_args(argv)

    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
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
        pygame.display.set_icon(pygame.transform.smoothscale(game.sheet["slime_green_1"], (64, 64)))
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
