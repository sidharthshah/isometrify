"""Game loop logic, camera, world rendering and input handling for ISOMETRIFY."""

from __future__ import annotations

import math
import os
import random
from collections import deque

import pygame

import settings as S
from settings import (
    WIDTH, HEIGHT, WORLD_SIZE, HALF_W, HALF_H, SLOTS, BUILD_DEFS, ENEMY_DEFS, SLIME_COLORS,
    START_CRYSTALS, CORE_HP, FIRST_BUILD_TIME, BUILD_TIME, REPAIR_COST, REPAIR_AMOUNT,
    EARLY_CALL_BONUS, WAVES_TO_WIN, MINE_RANGE, MINE_HIT_TIME, CRYSTAL_PER_HIT,
    WATER_ANIM_CYCLE, WATER_ANIM_STEPS,
    STRIKE_RANGE, STRIKE_DAMAGE, STRIKE_STUN, STRIKE_COOLDOWN, STRIKE_KNOCKBACK,
    AURA_RANGE, NODE_RESPAWN_TIME_CAMPAIGN, NODE_RESPAWN_TIME_BLITZ,
    ZOOM_MIN, ZOOM_MAX,
    wave_bonus,
    UI_BG, UI_TEXT, UI_MUTED, UI_AMBER, UI_CYAN, UI_GREEN, UI_RED, UI_GOLD, UI_ESSENCE,
)
from tech_tree import (
    BRANCHES, BRANCH_META, TECH_NODES, TECH_BY_ID,
    nodes_for_branch, available_tp as calc_available_tp,
    can_unlock as can_unlock_tech, is_building_unlocked,
)
from achievements import (
    ACHIEVEMENTS, RARITY_META, default_stats, check_new_achievements,
)
from levels import (
    LEVELS, DIFFICULTIES, DIFFICULTY_META, LevelDef,
    MODE_CAMPAIGN, MODE_BLITZ, BLITZ_PRESETS, blitz_stage_info, blitz_boss_times,
    get_level, levels_for_difficulty, level_wave_recipe,
    calc_stars, load_full_progress, save_full_progress,
)
from spritesheet import get_sheet, make_flash
from tech_sheet import build_tech_sheet, export_tech_assets, load_tech_sheet
from world import World, INF
from entities import Player, Enemy, Tower, Arrow, MortarShell, Effect, Particle, FloatText, LightningArc
from hud import HUD
from audio import Audio
from ui import draw_text, draw_diamond_tile

OCEAN_DEEP = (21, 46, 90)


def _blend_surface_bytes(ba, bb, size, t):
    """Alpha-correct linear crossfade of two RGBA byte buffers -> Surface."""
    if t <= 0.0:
        return None
    inv = 1.0 - t
    out = bytearray(len(ba))
    for i in range(0, len(ba), 4):
        out[i] = int(ba[i] * inv + bb[i] * t + 0.5)
        out[i + 1] = int(ba[i + 1] * inv + bb[i + 1] * t + 0.5)
        out[i + 2] = int(ba[i + 2] * inv + bb[i + 2] * t + 0.5)
        out[i + 3] = int(ba[i + 3] * inv + bb[i + 3] * t + 0.5)
    surf = pygame.image.frombytes(bytes(out), size, "RGBA")
    return surf


KEY_A_LEFT = (pygame.K_a, pygame.K_LEFT)
KEY_D_RIGHT = (pygame.K_d, pygame.K_RIGHT)
KEY_W_UP = (pygame.K_w, pygame.K_UP)
KEY_S_DOWN = (pygame.K_s, pygame.K_DOWN)


class Game:
    def __init__(self, screen, seed=None, asset_dir=None, use_png=False, sheet_path=None,
                 level=None, save_path=None, mode=MODE_CAMPAIGN, blitz_diff="easy",
                 debug=False):
        self.screen = screen
        self.seed = seed
        self.debug = bool(debug)
        self.fps_display = 0.0
        self.frame_ms = 0.0
        self._fps_accum = 0.0
        self._fps_frames = 0
        self.save_path = save_path
        full = load_full_progress(save_path)
        self.progress = full["stars"]
        self.blitz_progress = full["blitz"]
        self.unlocked_tech = set(full.get("tech", set()))
        self.unlocked_achievements = set(full.get("achievements", set()))
        self.stats = dict(full.get("stats", default_stats()))
        self.tech_return_state = "title"
        self.tech_branch_idx = 0
        self.tech_tier_idx = 0
        self.essence = 0
        self.mode = mode if mode in (MODE_CAMPAIGN, MODE_BLITZ) else MODE_CAMPAIGN
        self.blitz_diff = blitz_diff if blitz_diff in BLITZ_PRESETS else "easy"
        self.blitz_preset = BLITZ_PRESETS[self.blitz_diff]
        self.blitz_elapsed = 0.0
        self.blitz_remaining = self.blitz_preset.duration
        self.blitz_spawn_t = 0.0
        self.blitz_trickle_t = 0.0
        self.blitz_tier = 1
        self.blitz_tier_label = "SKIRMISH"
        self.blitz_boss_queue = []
        self.blitz_new_best = False
        self.level_def = get_level(level) if level is not None else LEVELS[0]
        self.select_diff = self.level_def.difficulty
        self.select_idx = levels_for_difficulty(self.select_diff).index(self.level_def)
        self.last_stars = 0
        self.waves_to_win = self.level_def.waves
        self.first_build_time = self.level_def.first_build_time
        self.build_time = self.level_def.build_time
        self.enemy_speed_mult = self.level_def.enemy_speed_mult
        if not pygame.font.get_init():
            pygame.font.init()
        self.sheet = get_sheet(asset_dir, use_png=use_png, sheet_path=sheet_path)
        self._build_variant_sprites()
        tech_path = os.path.join(asset_dir, "spritesheet_tech.png") if asset_dir else os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "assets", "spritesheet_tech.png"
        )
        if asset_dir and not os.path.exists(tech_path):
            export_tech_assets(build_tech_sheet(), asset_dir)
        if os.path.exists(tech_path):
            self.sheet.update(load_tech_sheet(tech_path))
        self.flash = make_flash(self.sheet)
        self.zoom = 1.0
        self.world_surf = pygame.Surface((WIDTH, HEIGHT))
        self.arrow_cache = {}
        self.mortar_shadow = pygame.Surface((24, 12), pygame.SRCALPHA)
        pygame.draw.ellipse(self.mortar_shadow, (8, 14, 22, 96), (2, 2, 20, 8))
        # calm water: all sea tiles share one slow, smooth crossfade through the 3 water
        # frames (with static left/right mirrors for variety) instead of flickering phases
        self._build_water_frames()
        self.range_cache = {}
        self.keys = set()
        self.mouse = (WIDTH // 2, HEIGHT // 2)
        self.mouse_held = False
        self.space_held = False
        self.anim_time = 0.0
        self.cam_x = self.cam_y = 0.0
        self.shake_x = self.shake_y = 0.0
        self.shake_t = 0.0
        self.shake_dur = 1.0
        self.shake_amp = 0.0
        self.state = "title"
        self.running = True
        self.endless = False
        self.hud = HUD(self)
        self.hud.reset()
        self.audio = Audio()
        self.step_t = 0.0
        self.tower_stamp = 0
        self._load_cursors()
        self.rng = random.Random(seed)
        self.new_game(seed=seed, keep_state=True, level=self.level_def)
        self.state = "title"
        self.snap_camera()

    # ======================================================= variant sprites
    def _tint(self, src, color, boost=0):
        img = src.copy()
        img.fill((color[0], color[1], color[2], 255), special_flags=pygame.BLEND_RGBA_MULT)
        if boost:
            img.fill((boost, boost, boost, 0), special_flags=pygame.BLEND_RGBA_ADD)
        return img

    def _build_variant_sprites(self):
        """Synthesize distinct 64x64 sprites for Phase 3 towers & slimes from the atlas."""
        sh = self.sheet

        # --- Arc Spire (tesla): electric violet/cyan spire with coil ring
        for lvl in range(1, 4):
            base = self._tint(sh["bld_spire_%d" % lvl], (156, 198, 255), boost=20)
            y_coil = 24 - lvl * 3
            pygame.draw.ellipse(base, (90, 224, 255, 220), (20, y_coil, 24, 9), 2)
            pygame.draw.circle(base, (220, 248, 255), (32, y_coil + 4), 4 + (lvl == 3))
            sh["bld_tesla_%d" % lvl] = base
        icon_t = self._tint(sh["icon_spire"], (120, 218, 255), boost=25)
        pygame.draw.lines(icon_t, (255, 255, 255), False,
                          [(35, 14), (26, 30), (33, 30), (25, 48)], 3)
        sh["icon_tesla"] = icon_t

        # --- Crystal Drill (harvester): teal/gold pedestal with floating crystal
        for lvl in range(1, 4):
            base = self._tint(sh["bld_frost_%d" % lvl], (255, 224, 140), boost=14)
            y_c = 22 - lvl * 2
            pts = [(32, y_c - 10), (39, y_c), (32, y_c + 10), (25, y_c)]
            pygame.draw.polygon(base, (88, 236, 255), pts)
            pygame.draw.polygon(base, (230, 252, 255), pts, 2)
            sh["bld_harvester_%d" % lvl] = base
        icon_h = self._tint(sh["icon_crystal"], (255, 226, 128), boost=18)
        pygame.draw.circle(icon_h, (96, 240, 255, 210), (32, 32), 16, 2)
        sh["icon_harvester"] = icon_h

        # --- Stone Wall (barricade): solid isometric masonry block per level
        for lvl in range(1, 4):
            surf = pygame.Surface((64, 64), pygame.SRCALPHA)
            h = 13 + lvl * 5
            top_c = (164, 174, 192) if lvl == 1 else ((184, 194, 212) if lvl == 2 else (206, 214, 230))
            left_c = (112, 122, 140) if lvl == 1 else ((128, 140, 158) if lvl == 2 else (142, 154, 174))
            right_c = (86, 94, 112) if lvl == 1 else ((98, 108, 128) if lvl == 2 else (112, 124, 144))
            cy = 48
            # left face
            pygame.draw.polygon(surf, left_c, [(10, cy - 11), (32, cy), (32, cy - h), (10, cy - 11 - h)])
            # right face
            pygame.draw.polygon(surf, right_c, [(54, cy - 11), (32, cy), (32, cy - h), (54, cy - 11 - h)])
            # top face
            pygame.draw.polygon(surf, top_c, [(32, cy - 22 - h), (54, cy - 11 - h), (32, cy - h), (10, cy - 11 - h)])
            # battlements / iron trim on higher levels
            if lvl >= 2:
                pygame.draw.line(surf, (230, 238, 252), (10, cy - 11 - h), (32, cy - h), 2)
                pygame.draw.line(surf, (230, 238, 252), (32, cy - h), (54, cy - 11 - h), 2)
            if lvl == 3:
                pygame.draw.polygon(surf, (255, 204, 96), [(26, cy - 11 - h), (32, cy - 14 - h), (38, cy - 11 - h), (32, cy - 8 - h)])
            sh["bld_wall_%d" % lvl] = surf
        iw = pygame.Surface((64, 64), pygame.SRCALPHA)
        pygame.draw.polygon(iw, (192, 202, 222), [(32, 12), (52, 22), (32, 32), (12, 22)])
        pygame.draw.polygon(iw, (124, 134, 156), [(12, 22), (32, 32), (32, 50), (12, 40)])
        pygame.draw.polygon(iw, (92, 102, 122), [(52, 22), (32, 32), (32, 50), (52, 40)])
        sh["icon_wall"] = iw

        # --- Healer Slime (moss emerald + mint cross)
        for i in range(4):
            base = self._tint(sh["slime_green_%d" % i], (110, 244, 210), boost=18)
            pygame.draw.rect(base, (255, 255, 255), (30, 14, 4, 10), border_radius=1)
            pygame.draw.rect(base, (255, 255, 255), (27, 17, 10, 4), border_radius=1)
            sh["slime_healer_%d" % i] = base

        # --- Armored Slime (steel-grey brute silhouette + rim)
        for i in range(4):
            base = self._tint(sh["slime_brute_%d" % i], (156, 174, 198), boost=20)
            pygame.draw.ellipse(base, (226, 238, 252, 210), (16, 22, 32, 24), 2)
            sh["slime_armored_%d" % i] = base

        # --- Splitter Slime (lime-gold + twin core dots)
        for i in range(4):
            base = self._tint(sh["slime_green_%d" % i], (244, 236, 98), boost=16)
            pygame.draw.circle(base, (255, 255, 210), (26, 30), 3)
            pygame.draw.circle(base, (255, 255, 210), (38, 30), 3)
            sh["slime_splitter_%d" % i] = base

        # --- Mini Slime (compact scaled lime-gold slime anchored at (32, 48))
        for i in range(4):
            src = sh["slime_splitter_%d" % i]
            small = pygame.transform.smoothscale(src, (38, 38))
            canvas = pygame.Surface((64, 64), pygame.SRCALPHA)
            canvas.blit(small, (13, 20))
            sh["slime_mini_%d" % i] = canvas

        # --- Laser Obelisk (magenta/amber crystal beam pillar)
        for lvl in range(1, 4):
            base = self._tint(sh["bld_spire_%d" % lvl], (255, 138, 210), boost=18)
            y_eye = 22 - lvl * 3
            pygame.draw.circle(base, (255, 92, 168), (32, y_eye), 6 + (lvl == 3))
            pygame.draw.circle(base, (255, 240, 248), (32, y_eye), 3)
            sh["bld_laser_%d" % lvl] = base
        icon_l = self._tint(sh["icon_spire"], (255, 118, 198), boost=20)
        pygame.draw.line(icon_l, (255, 236, 250), (32, 12), (32, 48), 3)
        sh["icon_laser"] = icon_l

        # --- Flame Trap (isometric burning brazier ground tile)
        for lvl in range(1, 4):
            surf = pygame.Surface((64, 64), pygame.SRCALPHA)
            pts = [(32, 34), (54, 45), (32, 56), (10, 45)]
            pygame.draw.polygon(surf, (76, 42, 32), pts)
            pygame.draw.polygon(surf, (255, 138, 52), pts, 2)
            inner = [(32, 38), (46, 45), (32, 52), (18, 45)]
            flame_c = (255, 168, 54) if lvl == 1 else ((255, 126, 46) if lvl == 2 else (255, 92, 68))
            pygame.draw.polygon(surf, flame_c, inner)
            pygame.draw.circle(surf, (255, 238, 148), (32, 44), 4 + lvl)
            sh["bld_trap_%d" % lvl] = surf
        it = pygame.Surface((64, 64), pygame.SRCALPHA)
        pygame.draw.polygon(it, (92, 48, 36), [(32, 22), (54, 34), (32, 46), (10, 34)])
        pygame.draw.polygon(it, (255, 132, 52), [(32, 14), (42, 34), (32, 42), (22, 34)])
        pygame.draw.circle(it, (255, 236, 132), (32, 33), 6)
        sh["icon_trap"] = it

        # --- Essence icon (violet glowing orb/diamond)
        sh["icon_essence"] = self._tint(sh["icon_crystal"], (218, 126, 255), boost=22)

        # --- Tech Tree icon (branching glowing node network)
        itech = pygame.Surface((64, 64), pygame.SRCALPHA)
        pygame.draw.circle(itech, (80, 176, 255, 44), (32, 32), 26)
        root = (32, 50)
        mid = (32, 34)
        left = (15, 18)
        top = (32, 13)
        right = (49, 18)
        # connecting edges
        pygame.draw.line(itech, (130, 210, 255), root, mid, 4)
        pygame.draw.line(itech, (130, 210, 255), mid, left, 3)
        pygame.draw.line(itech, (130, 210, 255), mid, top, 3)
        pygame.draw.line(itech, (130, 210, 255), mid, right, 3)
        # glowing nodes
        for pt, col, r in (
            (root, (255, 196, 84), 6),
            (mid, (118, 226, 138), 6),
            (left, (110, 228, 246), 6),
            (top, (255, 196, 84), 6),
            (right, (255, 118, 128), 6),
        ):
            pygame.draw.circle(itech, (20, 28, 52), pt, r + 2)
            pygame.draw.circle(itech, col, pt, r)
            pygame.draw.circle(itech, (255, 255, 255), (pt[0] - 2, pt[1] - 2), 2)
        sh["icon_tech_tree"] = itech

        # --- Shield Slime (cyan energy bubble around purple/blue slime)
        for i in range(4):
            base = self._tint(sh["slime_purple_%d" % i], (138, 222, 255), boost=18)
            pygame.draw.ellipse(base, (120, 234, 255, 220), (14, 16, 36, 34), 2)
            sh["slime_shield_%d" % i] = base

        # --- Warden Slime (magic-resistant violet brute)
        for i in range(4):
            base = self._tint(sh["slime_brute_%d" % i], (192, 122, 255), boost=18)
            pygame.draw.ellipse(base, (226, 186, 255, 210), (16, 22, 32, 24), 2)
            sh["slime_warden_%d" % i] = base

        # --- Siege Bomber (crimson glowing volatile slime)
        for i in range(4):
            base = self._tint(sh["slime_brute_%d" % i], (255, 92, 82), boost=22)
            pygame.draw.circle(base, (255, 236, 120), (32, 22), 4 + (i % 2))
            sh["slime_bomber_%d" % i] = base

        # --- Slime Overlord (giant magenta/crimson boss)
        for i in range(4):
            base = self._tint(sh["slime_king_%d" % i], (255, 108, 178), boost=20)
            pygame.draw.ellipse(base, (255, 212, 102, 210), (12, 12, 40, 38), 2)
            sh["slime_overlord_%d" % i] = base

    # ================================================================ water
    def _build_water_frames(self):
        """Pre-blend the 3 water frames into a gentle cyclic crossfade sequence."""
        src = [self.sheet["tile_water_%d" % i] for i in range(3)]
        size = src[0].get_size()
        data = [pygame.image.tobytes(f, "RGBA") for f in src]
        steps = max(1, int(WATER_ANIM_STEPS))
        base_cycle = []
        for i in range(3):
            a, b = src[i], src[(i + 1) % 3]
            for sindex in range(steps):
                t = sindex / float(steps)
                if sindex == 0:
                    base_cycle.append(a)
                else:
                    base_cycle.append(_blend_surface_bytes(data[i], data[(i + 1) % 3], size, t))
        self.water_cycle = [(surf, pygame.transform.flip(surf, True, False)) for surf in base_cycle]
        self.water_frame_count = len(base_cycle)

    def _water_frame_index(self):
        if WATER_ANIM_CYCLE <= 0.0 or self.water_frame_count <= 0:
            return 0
        phase = (self.anim_time / float(WATER_ANIM_CYCLE)) % 1.0
        return int(phase * self.water_frame_count) % self.water_frame_count

    # ================================================================ cursor
    def _load_cursors(self):
        """Kenney Cursor Pack arrow + hand cursor (silently skipped if unavailable)."""
        self.cursors = {}
        self._cursor_name = None
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "kenney", "cursor")
        try:
            arrow = pygame.image.load(os.path.join(base, "pointer_a.png")).convert_alpha()
            hand = pygame.image.load(os.path.join(base, "hand_point.png")).convert_alpha()
            self.cursors = {
                "arrow": pygame.cursors.Cursor((11, 8), arrow),
                "hand": pygame.cursors.Cursor((7, 5), hand),
            }
        except Exception:
            self.cursors = {}

    def _update_cursor(self):
        if not self.cursors:
            return
        want = "arrow"
        if self.state in ("title", "level_select", "blitz_select", "tech_tree", "achievements", "victory", "gameover", "paused"):
            want = "hand"
        elif self.state == "playing":
            hud = self.hud
            if hud.hit_slot(self.mouse) is not None:
                want = "hand"
            elif hud.tech_hud_btn.collidepoint(self.mouse):
                want = "hand"
            elif (self.selected_tower is not None and
                  (hud.btn_upgrade.collidepoint(self.mouse) or hud.btn_sell.collidepoint(self.mouse))):
                want = "hand"
            elif self.phase == "build" and hud.wave_panel.collidepoint(self.mouse):
                want = "hand"
        if want != self._cursor_name:
            try:
                pygame.mouse.set_cursor(self.cursors[want])
                self._cursor_name = want
            except Exception:
                pass

    # ============================================================== tech tree
    def has_tech(self, tech_id: str) -> bool:
        return tech_id in self.unlocked_tech

    def available_tp(self) -> int:
        return calc_available_tp(self.progress, self.blitz_progress, self.unlocked_tech)

    def _selected_tech_node(self):
        branch = BRANCHES[self.tech_branch_idx % len(BRANCHES)]
        nodes = nodes_for_branch(branch)
        return nodes[max(0, min(self.tech_tier_idx, len(nodes) - 1))]

    def _clear_input(self):
        self.keys.clear()
        self.mouse_held = False
        self.space_held = False

    def _open_mode_menu(self):
        if self.mode == MODE_BLITZ:
            self.open_blitz_select()
        else:
            self.open_level_select()

    def _move_input(self):
        mx = my = 0.0
        keys = self.keys
        if any(k in keys for k in KEY_A_LEFT):
            mx -= 1.0
            my += 1.0
        if any(k in keys for k in KEY_D_RIGHT):
            mx += 1.0
            my -= 1.0
        if any(k in keys for k in KEY_W_UP):
            mx -= 1.0
            my -= 1.0
        if any(k in keys for k in KEY_S_DOWN):
            mx += 1.0
            my += 1.0
        return mx, my

    def _spawn_mini_cluster(self, x, y, count, radius=0.4):
        for i in range(count):
            ang = (math.tau * i / max(1, count)) + self.rng.uniform(-0.4, 0.4)
            mx = x + math.cos(ang) * radius
            my = y + math.sin(ang) * radius
            if not (self.world.in_bounds(int(mx), int(my)) and not self.world.solid[int(my)][int(mx)]):
                mx, my = x, y
            self.enemies.append(Enemy("mini", mx, my, self.wave_hp_mult,
                                      phase=self.rng.uniform(0.0, 4.0),
                                      speed_mult=self.enemy_speed_mult))

    def open_tech_tree(self, return_state=None):
        self.audio.play("ui_switch")
        if return_state is not None:
            self.tech_return_state = return_state
        elif self.state in ("title", "level_select", "blitz_select", "playing", "paused"):
            self.tech_return_state = self.state
        self.state = "tech_tree"
        self._clear_input()

    def _save_all(self):
        save_full_progress(
            self.progress, self.blitz_progress, self.save_path,
            self.unlocked_tech, self.unlocked_achievements, self.stats,
        )

    def _check_achievements(self, save=True):
        newly = check_new_achievements(
            self.unlocked_achievements, self.stats,
            self.progress, self.blitz_progress, self.unlocked_tech,
        )
        for ach in newly:
            rcol = RARITY_META[ach.rarity]["color"]
            self.hud.add_notice("BADGE: %s" % ach.name, color=rcol, icon="icon_coin", life=4.2)
            self.audio.play("confirm", volume=0.85)
        if newly and save:
            self._save_all()
        return newly

    def open_achievements(self):
        self.audio.play("ui_switch")
        self._clear_input()
        self.state = "achievements"

    def unlock_tech(self, tech_id: str) -> bool:
        ok, reason = can_unlock_tech(tech_id, self.unlocked_tech, self.available_tp())
        if not ok:
            self.audio.play("error")
            return False
        self.unlocked_tech.add(tech_id)
        self._check_achievements(save=False)
        self._save_all()
        self.audio.play("confirm")
        return True

    def mine_range(self) -> float:
        return MINE_RANGE * (1.25 if self.has_tech("pro_magnet") else 1.0)

    def aura_range(self) -> float:
        return AURA_RANGE + (0.6 if self.has_tech("pro_aura") else 0.0)

    # =============================================================== new game
    def _selected_level_def(self) -> LevelDef:
        lvl_list = levels_for_difficulty(self.select_diff)
        idx = max(0, min(self.select_idx, len(lvl_list) - 1))
        return lvl_list[idx]

    def set_select_difficulty(self, diff):
        if diff not in DIFFICULTIES:
            return
        self.select_diff = diff
        lvl_list = levels_for_difficulty(diff)
        self.select_idx = max(0, min(self.select_idx, len(lvl_list) - 1))

    def open_level_select(self, difficulty=None):
        self.audio.play("ui_switch")
        if difficulty is not None and difficulty in DIFFICULTIES:
            self.select_diff = difficulty
            self.select_idx = 0
        else:
            self.select_diff = self.level_def.difficulty
            lvl_list = levels_for_difficulty(self.select_diff)
            try:
                self.select_idx = lvl_list.index(self.level_def)
            except ValueError:
                self.select_idx = 0
        self.state = "level_select"
        self._clear_input()

    def go_to_main_menu(self):
        self.audio.play("ui_switch")
        self.selected_tower = None
        self.player.mining = False
        self._clear_input()
        self.state = "title"
        self.snap_camera()

    def open_blitz_select(self, difficulty=None):
        self.audio.play("ui_switch")
        if difficulty is not None and difficulty in BLITZ_PRESETS:
            self.blitz_diff = difficulty
        self.state = "blitz_select"
        self._clear_input()

    def start_level(self, level_id):
        self.mode = MODE_CAMPAIGN
        lv = level_id if isinstance(level_id, LevelDef) else get_level(level_id)
        self.select_diff = lv.difficulty
        self.select_idx = levels_for_difficulty(lv.difficulty).index(lv)
        self.new_game(keep_state=True, level=lv)
        self._clear_input()
        self.start_run()

    def start_blitz(self, difficulty=None, seed=None):
        self.mode = MODE_BLITZ
        if difficulty is not None and difficulty in BLITZ_PRESETS:
            self.blitz_diff = difficulty
        self.blitz_preset = BLITZ_PRESETS[self.blitz_diff]
        self.new_game(seed=seed, keep_state=True)
        self._clear_input()
        self.start_run()

    def _record_blitz_result(self, cleared):
        diff = self.blitz_diff
        prev = self.blitz_progress.get(diff, {"cleared": False, "best_time": 0.0, "best_stars": 0})
        survived = min(self.blitz_preset.duration, self.blitz_elapsed)
        stars = calc_stars(self.core_hp, self.core_max) if cleared else 0
        self.last_stars = stars
        new_best = False
        if cleared:
            if not prev["cleared"] or stars > prev["best_stars"]:
                new_best = True
            self.blitz_progress[diff] = {
                "cleared": True,
                "best_time": self.blitz_preset.duration,
                "best_stars": max(prev["best_stars"], stars),
            }
        else:
            if not prev["cleared"] and survived > prev["best_time"]:
                new_best = True
            self.blitz_progress[diff] = {
                "cleared": prev["cleared"],
                "best_time": max(prev["best_time"], survived),
                "best_stars": prev["best_stars"],
            }
        self.blitz_new_best = new_best
        self._check_achievements(save=False)
        self._save_all()

    def start_next_level(self):
        if self.level_def.id < len(LEVELS):
            self.start_level(self.level_def.id + 1)
        else:
            self.open_level_select("hard")

    def new_game(self, seed=None, keep_state=False, level=None):
        if level is not None:
            self.mode = MODE_CAMPAIGN
            self.level_def = level if isinstance(level, LevelDef) else get_level(level)

        if self.mode == MODE_BLITZ:
            bp = BLITZ_PRESETS[self.blitz_diff]
            self.blitz_preset = bp
            world_seed = seed if seed is not None else random.randrange(1 << 30)
            self.world = World(
                WORLD_SIZE,
                random.Random(world_seed),
                portal_count=bp.portal_count,
                node_count=bp.node_count,
            )
            self.rng = random.Random(world_seed + 7919)
            self.world_seed = world_seed
            start_crystals = bp.start_crystals
            core_hp = bp.core_hp
            self.waves_to_win = 0
            self.first_build_time = 0.0
            self.build_time = 0.0
            self.enemy_speed_mult = bp.enemy_speed_mult
            self.blitz_elapsed = 0.0
            self.blitz_remaining = bp.duration
            self.blitz_spawn_t = 4.5
            self.blitz_trickle_t = bp.trickle_interval
            self.blitz_tier = 1
            self.blitz_tier_label = "SKIRMISH"
            self.blitz_boss_queue = list(blitz_boss_times(bp))
            self.blitz_new_best = False
        else:
            lv = self.level_def
            world_seed = seed if seed is not None else lv.seed
            self.world = World(
                WORLD_SIZE,
                random.Random(world_seed),
                archetype=lv.archetype,
                landmark=lv.landmark,
                node_layout=lv.node_layout,
                portal_count=lv.portal_count,
                node_count=lv.node_count,
                pond_chance=lv.pond_chance,
            )
            self.rng = random.Random(world_seed + 7919)
            self.world_seed = world_seed
            start_crystals = lv.start_crystals
            core_hp = lv.core_hp
            self.waves_to_win = lv.waves
            self.first_build_time = lv.first_build_time
            self.build_time = lv.build_time
            self.enemy_speed_mult = lv.enemy_speed_mult

        self.last_stars = 0

        # find a clear starting spot close to the core
        cx, cy = self.world.core
        best = None
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                tx, ty = cx + dx, cy + dy
                if self.world.walkable(tx, ty):
                    score = abs(dx - 1) + abs(dy - 2)
                    if best is None or score < best[0]:
                        best = (score, tx, ty)
        self.player = Player(best[1] + 0.5, best[2] + 0.5)

        self.enemies = []
        self.towers = []
        self.arrows = []
        self.shells = []
        self.arcs = []
        self.effects = []
        self.particles = []
        self.floats = []
        self.node_respawn_queue = []

        self.crystals = start_crystals
        self.essence = 0
        self.crystals_mined = 0
        self.kills = 0
        self.towers_built = 0
        self.waves_cleared = 0
        self.play_time = 0.0
        self.core_hp = core_hp
        self.core_max = core_hp
        self.core_flash = 0.0

        self.wave = 0
        self.phase = "blitz" if self.mode == MODE_BLITZ else "build"
        self.phase_t = self.first_build_time
        self.wave_t = 0.0
        self.pending = []
        self.wave_total = 0
        self.wave_hp_mult = 1.0
        self.spawn_idx = 0

        self.slot = 0
        self.selected_tower = None
        self.hover_tile = None
        self.mine_target = None
        self.mine_cycle = 0.0
        self.step_t = 0.0
        self.tower_stamp += 1
        self.endless = False

        self.shake_t = 0.0
        self.shake_x = self.shake_y = 0.0
        self.hud.reset()
        if not keep_state:
            self.state = "playing"
            self._clear_input()
        self.snap_camera()

    def start_run(self):
        self.audio.play("ui_click")
        self.state = "playing"
        if self.mode == MODE_BLITZ:
            bp = self.blitz_preset
            dmeta = DIFFICULTY_META[bp.difficulty]
            mins, secs = divmod(int(bp.duration), 60)
            self.phase = "blitz"
            self.hud.show_banner(
                "BLITZ · %s" % dmeta["label"],
                "Survive %d:%02d  ·  %d portals  ·  non-stop rush" % (mins, secs, len(self.world.portals)),
                color=dmeta["color"], life=2.6,
            )
            self.hud.add_notice("Mine & build fast! Passive crystals enabled",
                                color=UI_CYAN, icon="icon_crystal", life=4.2)
            return
        lv = self.level_def
        dmeta = DIFFICULTY_META[lv.difficulty]
        self.phase = "build"
        self.phase_t = self.first_build_time
        self.hud.show_banner(
            "LVL %d · %s" % (lv.id, lv.name.upper()),
            "%s  ·  %d portals  ·  survive %d waves" % (dmeta["label"], len(self.world.portals), self.waves_to_win),
            color=dmeta["color"], life=2.8,
        )
        self.hud.add_notice("Mine crystal nodes with SPACE / LMB", color=UI_CYAN,
                            icon="icon_crystal", life=4.5)

    def continue_endless(self):
        self.audio.play("ui_switch")
        self.endless = True
        self.state = "playing"
        self.phase = "build"
        self.phase_t = self.build_time
        self.hud.add_notice("Endless waves unlocked!", color=UI_GOLD, icon="icon_skull", life=3.6)

    # ================================================================= input
    def handle_event(self, ev):
        if ev.type == pygame.KEYDOWN:
            self.keys.add(ev.key)
            if ev.key == pygame.K_SPACE:
                self.space_held = True
            self._key_down(ev.key)
        elif ev.type == pygame.KEYUP:
            self.keys.discard(ev.key)
            if ev.key == pygame.K_SPACE:
                self.space_held = False
        elif ev.type == pygame.MOUSEMOTION:
            self.mouse = ev.pos
        elif ev.type == pygame.MOUSEBUTTONDOWN:
            self.mouse = ev.pos
            if ev.button == 1:
                self.mouse_held = True
                self._click(ev.pos)
            elif ev.button == 3:
                self._right_click()
        elif ev.type == pygame.MOUSEBUTTONUP:
            if ev.button == 1:
                self.mouse_held = False
        elif ev.type == pygame.MOUSEWHEEL and self.state == "playing":
            self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, round(self.zoom + ev.y * 0.1, 2)))

    def _key_down(self, k):
        st = self.state
        if k == pygame.K_F11:
            try:
                pygame.display.toggle_fullscreen()
            except Exception:
                pass
            return
        if k == pygame.K_F3:
            self.debug = not self.debug
            self.audio.play("ui_click", volume=0.6)
            return
        if k == pygame.K_m:
            muted = self.audio.toggle_mute()
            if st != "title":
                self.hud.add_notice("Audio muted  (M)" if muted else "Audio on  (M)",
                                    color=UI_MUTED if muted else UI_CYAN, life=2.0)
            return
        if st == "title":
            if k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_c):
                self.open_level_select()
            elif k == pygame.K_b:
                self.open_blitz_select()
            elif k == pygame.K_t:
                self.open_tech_tree("title")
            elif k == pygame.K_a:
                self.open_achievements()
            elif k == pygame.K_ESCAPE:
                self.running = False
            return
        if st == "achievements":
            if k in (pygame.K_ESCAPE, pygame.K_a, pygame.K_RETURN, pygame.K_KP_ENTER):
                self.audio.play("ui_switch")
                self.state = "title"
            return
        if st == "tech_tree":
            if k in (pygame.K_ESCAPE, pygame.K_t):
                self.audio.play("ui_switch")
                self.state = self.tech_return_state
            elif k in (pygame.K_LEFT, pygame.K_a):
                self.audio.play("ui_click", volume=0.6)
                self.tech_branch_idx = (self.tech_branch_idx - 1) % len(BRANCHES)
            elif k in (pygame.K_RIGHT, pygame.K_d):
                self.audio.play("ui_click", volume=0.6)
                self.tech_branch_idx = (self.tech_branch_idx + 1) % len(BRANCHES)
            elif k in (pygame.K_UP, pygame.K_w):
                self.audio.play("ui_click", volume=0.6)
                self.tech_tier_idx = (self.tech_tier_idx - 1) % 4
            elif k in (pygame.K_DOWN, pygame.K_s):
                self.audio.play("ui_click", volume=0.6)
                self.tech_tier_idx = (self.tech_tier_idx + 1) % 4
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.unlock_tech(self._selected_tech_node().id)
            return
        if st == "blitz_select":
            if k == pygame.K_ESCAPE:
                self.audio.play("ui_switch")
                self.state = "title"
            elif k == pygame.K_t:
                self.open_tech_tree("blitz_select")
            elif k in (pygame.K_LEFT, pygame.K_a, pygame.K_q):
                ci = (DIFFICULTIES.index(self.blitz_diff) - 1) % len(DIFFICULTIES)
                self.audio.play("ui_click", volume=0.7)
                self.blitz_diff = DIFFICULTIES[ci]
            elif k in (pygame.K_RIGHT, pygame.K_d, pygame.K_e, pygame.K_TAB):
                ci = (DIFFICULTIES.index(self.blitz_diff) + 1) % len(DIFFICULTIES)
                self.audio.play("ui_click", volume=0.7)
                self.blitz_diff = DIFFICULTIES[ci]
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.start_blitz(self.blitz_diff)
            return
        if st == "level_select":
            lvl_list = levels_for_difficulty(self.select_diff)
            if k == pygame.K_ESCAPE:
                self.audio.play("ui_switch")
                self.state = "title"
            elif k == pygame.K_t:
                self.open_tech_tree("level_select")
            elif k in (pygame.K_TAB, pygame.K_e):
                ci = (DIFFICULTIES.index(self.select_diff) + 1) % len(DIFFICULTIES)
                self.audio.play("ui_switch")
                self.set_select_difficulty(DIFFICULTIES[ci])
            elif k == pygame.K_q:
                ci = (DIFFICULTIES.index(self.select_diff) - 1) % len(DIFFICULTIES)
                self.audio.play("ui_switch")
                self.set_select_difficulty(DIFFICULTIES[ci])
            elif k in (pygame.K_RIGHT, pygame.K_d):
                self.audio.play("ui_click", volume=0.6)
                self.select_idx = (self.select_idx + 1) % len(lvl_list)
            elif k in (pygame.K_LEFT, pygame.K_a):
                self.audio.play("ui_click", volume=0.6)
                self.select_idx = (self.select_idx - 1) % len(lvl_list)
            elif k in (pygame.K_DOWN, pygame.K_s):
                self.audio.play("ui_click", volume=0.6)
                self.select_idx = (self.select_idx + 4) % len(lvl_list)
            elif k in (pygame.K_UP, pygame.K_w):
                self.audio.play("ui_click", volume=0.6)
                self.select_idx = (self.select_idx - 4) % len(lvl_list)
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.start_level(self._selected_level_def())
            return
        if st == "paused":
            if k in (pygame.K_p, pygame.K_ESCAPE):
                self.audio.play("ui_switch")
                self.state = "playing"
            elif k == pygame.K_t:
                self.open_tech_tree("paused")
            elif k == pygame.K_r:
                self.audio.play("ui_switch")
                self.new_game()
            elif k == pygame.K_l:
                self._open_mode_menu()
            elif k == pygame.K_q:
                self.go_to_main_menu()
            return
        if st == "victory":
            if self.mode == MODE_BLITZ:
                if k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_r):
                    self.start_blitz(self.blitz_diff)
                elif k == pygame.K_c:
                    self.open_level_select()
                elif k == pygame.K_l:
                    self.open_blitz_select()
                elif k == pygame.K_ESCAPE:
                    self.audio.play("ui_switch")
                    self.state = "title"
                return
            if k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_n):
                if self.level_def.id < len(LEVELS):
                    self.start_next_level()
                else:
                    self.continue_endless()
            elif k == pygame.K_e:
                self.continue_endless()
            elif k == pygame.K_r:
                self.audio.play("ui_switch")
                self.new_game()
            elif k == pygame.K_l:
                self.open_level_select()
            elif k == pygame.K_ESCAPE:
                self.audio.play("ui_switch")
                self.new_game(keep_state=True)
                self.state = "title"
            return
        if st == "gameover":
            if k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_r):
                self.audio.play("ui_click")
                self.new_game()
            elif k == pygame.K_l:
                self._open_mode_menu()
            elif k == pygame.K_ESCAPE:
                self.audio.play("ui_switch")
                self.new_game(keep_state=True)
                self.state = "title"
            return
        # ---- playing
        if k == pygame.K_ESCAPE:
            if self.selected_tower is not None or self.slot != 0:
                self.audio.play("ui_switch")
                self.selected_tower = None
                self.select_slot(0)
            else:
                self.audio.play("ui_switch")
                self.state = "paused"
            return
        if k == pygame.K_p:
            self.audio.play("ui_switch")
            self.state = "paused"
            return
        if pygame.K_1 <= k <= pygame.K_9:
            idx = k - pygame.K_1
            if idx < len(SLOTS):
                self.audio.play("ui_click")
                self.select_slot(idx)
            return
        if k == pygame.K_0 and len(SLOTS) >= 10:
            self.audio.play("ui_click")
            self.select_slot(9)
            return
        if k in (pygame.K_LSHIFT, pygame.K_RSHIFT):
            self.try_dash()
            return
        if k == pygame.K_u:
            self.try_upgrade()
            return
        if k == pygame.K_x:
            self.sell_selected()
            return
        if k == pygame.K_t:
            self.open_tech_tree("playing")
            return
        if k in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if self.phase == "build":
                self.call_wave_early()

    def _right_click(self):
        if self.state == "playing":
            if self.selected_tower is not None or self.slot != 0:
                self.audio.play("ui_switch")
            self.selected_tower = None
            self.select_slot(0)

    def _click(self, pos):
        st = self.state
        if st == "title":
            if self.hud.title_btn_blitz.collidepoint(pos):
                self.open_blitz_select()
            elif self.hud.title_btn_tech.collidepoint(pos):
                self.open_tech_tree("title")
            elif self.hud.title_btn_badges.collidepoint(pos):
                self.open_achievements()
            else:
                self.open_level_select()
            return
        if st == "achievements":
            if self.hud.ach_back_btn.collidepoint(pos):
                self.audio.play("ui_switch")
                self.state = "title"
            return
        if st == "tech_tree":
            hud = self.hud
            for (bi, ti), rect in hud.tech_node_rects.items():
                if rect.collidepoint(pos):
                    if bi == self.tech_branch_idx and ti == self.tech_tier_idx:
                        self.unlock_tech(self._selected_tech_node().id)
                    else:
                        self.audio.play("ui_click", volume=0.7)
                        self.tech_branch_idx = bi
                        self.tech_tier_idx = ti
                    return
            if hud.tech_unlock_btn.collidepoint(pos):
                self.unlock_tech(self._selected_tech_node().id)
                return
            if hud.tech_back_btn.collidepoint(pos):
                self.audio.play("ui_switch")
                self.state = self.tech_return_state
                return
            return
        if st == "blitz_select":
            hud = self.hud
            for diff, rect in hud.bz_card_rects.items():
                if rect.collidepoint(pos):
                    if diff == self.blitz_diff:
                        self.start_blitz(diff)
                    else:
                        self.audio.play("ui_click", volume=0.7)
                        self.blitz_diff = diff
                    return
            if hud.bz_play_btn.collidepoint(pos):
                self.start_blitz(self.blitz_diff)
                return
            if hud.bz_back_btn.collidepoint(pos):
                self.audio.play("ui_switch")
                self.state = "title"
                return
            return
        if st == "level_select":
            hud = self.hud
            for diff, rect in hud.ls_tab_rects.items():
                if rect.collidepoint(pos):
                    self.audio.play("ui_switch")
                    self.set_select_difficulty(diff)
                    return
            for i, rect in enumerate(hud.ls_card_rects):
                if rect.collidepoint(pos):
                    if i == self.select_idx:
                        self.start_level(self._selected_level_def())
                    else:
                        self.audio.play("ui_click", volume=0.7)
                        self.select_idx = i
                    return
            if hud.ls_play_btn.collidepoint(pos):
                self.start_level(self._selected_level_def())
                return
            if hud.ls_back_btn.collidepoint(pos):
                self.audio.play("ui_switch")
                self.state = "title"
                return
            return
        if st == "paused":
            if self.hud.pause_btn_menu.collidepoint(pos):
                self.go_to_main_menu()
            elif self.hud.pause_btn_mode.collidepoint(pos):
                self._open_mode_menu()
            elif self.hud.pause_btn_restart.collidepoint(pos):
                self.audio.play("ui_switch")
                self.new_game()
            else:
                self.audio.play("ui_switch")
                self.state = "playing"
            return
        if st == "victory":
            if self.mode == MODE_BLITZ:
                if self.hud.end_btn_levels.collidepoint(pos):
                    self.open_blitz_select()
                elif self.hud.end_btn_endless.collidepoint(pos):
                    self.open_level_select()
                elif self.hud.end_btn_retry.collidepoint(pos):
                    self.audio.play("ui_switch")
                    self.state = "title"
                else:
                    self.start_blitz(self.blitz_diff)
                return
            if self.hud.end_btn_primary.collidepoint(pos):
                if self.level_def.id < len(LEVELS):
                    self.start_next_level()
                else:
                    self.continue_endless()
            elif self.hud.end_btn_endless.collidepoint(pos):
                if self.level_def.id < len(LEVELS):
                    self.continue_endless()
                else:
                    self.audio.play("ui_switch")
                    self.new_game(keep_state=True)
                    self.state = "title"
            elif self.hud.end_btn_levels.collidepoint(pos):
                self.open_level_select()
            elif self.hud.end_btn_retry.collidepoint(pos):
                self.audio.play("ui_click")
                self.new_game()
            return
        if st == "gameover":
            if self.hud.end_btn_levels.collidepoint(pos):
                self._open_mode_menu()
            else:
                self.audio.play("ui_click")
                self.new_game()
            return
        if st != "playing":
            return
        idx = self.hud.hit_slot(pos)
        if idx is not None:
            self.audio.play("ui_click")
            self.select_slot(idx)
            return
        if self.hud.tech_hud_btn.collidepoint(pos):
            self.open_tech_tree("playing")
            return
        if self.hud.wave_panel.collidepoint(pos):
            if self.phase == "build":
                self.call_wave_early()
            return
        if self.selected_tower is not None:
            if self.hud.btn_upgrade.collidepoint(pos):
                self.try_upgrade()
                return
            if self.hud.btn_sell.collidepoint(pos):
                self.sell_selected()
                return
        if self.hud.mouse_over_ui(pos):
            return
        ht = self.tile_under_mouse(pos)
        if self.slot == 0:
            if ht is None:
                self.selected_tower = None
            else:
                tower = self.tower_at(*ht)
                if tower is not None and tower is not self.selected_tower:
                    self.audio.play("ui_click", volume=0.8)
                self.selected_tower = tower
            return
        sd = SLOTS[self.slot]
        if sd["kind"] == "build":
            if ht is not None:
                self.try_build(sd["id"], ht[0], ht[1])
        elif sd["kind"] == "repair":
            self.try_repair()

    def select_slot(self, i):
        self.slot = i
        self.selected_tower = None
        self.mine_cycle = 0.0
        self.player.mining = False
        self.player.mine_frame = 0

    # ================================================================ helpers
    def to_iso(self, gx, gy):
        return ((gx - gy) * HALF_W, (gx + gy) * HALF_H)

    def to_screen(self, gx, gy):
        ix, iy = self.to_iso(gx, gy)
        return (ix + self.cam_x + self.shake_x, iy + self.cam_y + self.shake_y)

    def tile_under_mouse(self, pos=None):
        mx, my = pos if pos is not None else self.mouse
        if abs(self.zoom - 1.0) > 1e-4:
            mx = (mx - WIDTH / 2.0) / self.zoom + WIDTH / 2.0
            my = (my - HEIGHT / 2.0) / self.zoom + HEIGHT / 2.0
        ix = mx - (self.cam_x + self.shake_x)
        iy = my - (self.cam_y + self.shake_y)
        gx = (ix / HALF_W + iy / HALF_H) / 2.0
        gy = (iy / HALF_H - ix / HALF_W) / 2.0
        tx, ty = int(math.floor(gx)), int(math.floor(gy))
        if self.world.in_bounds(tx, ty):
            return (tx, ty)
        return None

    def tower_at(self, tx, ty):
        for t in self.towers:
            if t.x == tx and t.y == ty:
                return t
        return None

    def deny(self, msg, flash=False):
        self.audio.play("error")
        self.hud.add_notice(msg, color=UI_RED, life=2.3)
        if flash:
            self.hud.flash_insufficient()

    # ================================================================ actions
    def try_build(self, kind, tx, ty):
        defn = BUILD_DEFS[kind]
        name = defn["name"]
        if not is_building_unlocked(kind, self.unlocked_tech):
            self.deny("Unlock %s in Tech Tree" % name)
            return
        ess_cost = int(defn.get("essence_cost", 0))
        ok, afford = self._build_check(tx, ty, cost=defn["costs"][0], essence_cost=ess_cost)
        if not ok:
            if not self.world.buildable(tx, ty):
                self.deny("Can't build there")
            elif math.hypot(self.player.x - (tx + 0.5), self.player.y - (ty + 0.5)) < 0.85:
                self.deny("You're standing there!")
            else:
                self.deny("A slime is in the way!")
            return
        if not afford:
            if self.essence < ess_cost:
                self.deny("Need %d Essence" % ess_cost, flash=True)
            else:
                self.deny("Not enough crystals", flash=True)
            return
        cost = defn["costs"][0]
        self.crystals -= cost
        self.essence -= ess_cost
        tower = Tower(kind, tx, ty)
        if self.has_tech("def_masonry"):
            tower.max_hp = int(round(tower.max_hp * 1.30))
            tower.hp = tower.max_hp
        self.towers.append(tower)
        self.towers_built += 1
        self.stats["towers_built"] += 1
        self._check_achievements(save=False)
        self.tower_stamp += 1
        if not defn.get("walkable", False):
            self.world.set_solid(tx, ty, True)
        cx, cy = tx + 0.5, ty + 0.5
        self.burst(cx, cy, (150, 220, 255), 10, speed=55, size=2.6)
        self.burst(cx, cy, (255, 206, 120), 6, speed=40, size=2.2)
        self.audio.play("build")
        bt = float(defn.get("build_time", 0.0))
        suffix = ("  -%dE" % ess_cost) if ess_cost > 0 else ""
        self.hud.add_notice("%s constructing (%.1fs)  -%d%s" % (name, bt, cost, suffix),
                            color=UI_AMBER, icon="icon_crystal")

    def on_tower_built_complete(self, tower):
        cx, cy = tower.x + 0.5, tower.y + 0.5
        self.burst(cx, cy, (255, 224, 120), 10, speed=58, size=2.6, life=0.45, y_off=-18)
        self.burst(cx, cy, (140, 232, 255), 6, speed=46, size=2.2, life=0.38, y_off=-18)
        self.audio.play("confirm", volume=0.7)

    def _build_check(self, tx, ty, cost=None, essence_cost=None):
        sd = SLOTS[self.slot] if self.slot < len(SLOTS) else None
        if sd is not None and sd["kind"] == "build" and cost is None:
            if not is_building_unlocked(sd["id"], self.unlocked_tech):
                return False, False
            essence_cost = int(BUILD_DEFS[sd["id"]].get("essence_cost", 0))
        if not self.world.buildable(tx, ty):
            return False, False
        cx, cy = tx + 0.5, ty + 0.5
        if math.hypot(self.player.x - cx, self.player.y - cy) < 0.85:
            return False, False
        for e in self.enemies:
            if e.alive and math.hypot(e.x - cx, e.y - cy) < 0.65:
                return False, False
        if cost is None:
            cost = sd["cost"] if sd else 0
        if essence_cost is None:
            essence_cost = 0
        return True, (self.crystals >= cost and self.essence >= essence_cost)

    def try_upgrade(self):
        t = self.selected_tower
        if t is None or not t.alive:
            return
        cost = t.upgrade_cost
        if cost is None:
            self.deny("Already at max level")
            return
        if self.crystals < cost:
            self.deny("Not enough crystals", flash=True)
            return
        self.crystals -= cost
        t.upgrade()
        cx, cy = t.x + 0.5, t.y + 0.5
        self.burst(cx, cy, (255, 214, 110), 14, speed=70, size=2.8)
        self.add_float(cx, cy, "LV %d" % t.level, UI_AMBER, size=22, bold=True, y_off=-52)
        self.audio.play("confirm")
        self.hud.add_notice("%s upgraded to Lv %d  -%d" % (t.defn["name"], t.level, cost),
                            color=UI_GREEN, icon="icon_upgrade")

    def sell_selected(self):
        t = self.selected_tower
        if t is None or not t.alive:
            return
        value = int(t.invested * (0.75 if self.has_tech("econ_market") else 0.5))
        name = t.defn["name"]
        self.crystals += value
        self.hud.pulse_crystals()
        self.add_float(t.x + 0.5, t.y + 0.5, "+%d" % value, UI_CYAN, size=20, bold=True, y_off=-40)
        self.remove_tower(t, destroyed=False)
        self.selected_tower = None
        self.audio.play("sell")
        self.hud.add_notice("%s sold  +%d" % (name, value), color=UI_AMBER, icon="icon_coin")

    def try_repair(self):
        if self.core_hp >= self.core_max:
            self.deny("Camp core is already full")
            return
        if self.crystals < REPAIR_COST:
            self.deny("Not enough crystals", flash=True)
            return
        self.crystals -= REPAIR_COST
        heal = min(REPAIR_AMOUNT, self.core_max - self.core_hp)
        self.core_hp += heal
        cx, cy = self.world.core[0] + 0.5, self.world.core[1] + 0.5
        self.add_float(cx, cy, "+%d" % heal, UI_GREEN, size=22, bold=True, y_off=-62)
        self.burst(cx, cy, (140, 230, 150), 12, speed=55, size=2.8, y_off=-24)
        self.audio.play("repair")
        self.hud.add_notice("Camp repaired  +%d HP  -%d" % (heal, REPAIR_COST),
                            color=UI_GREEN, icon="icon_repair")

    def call_wave_early(self):
        if self.state != "playing" or self.phase != "build":
            return
        bonus = EARLY_CALL_BONUS + (5 if self.has_tech("econ_market") else 0)
        self.crystals += bonus
        self.hud.pulse_crystals()
        self.hud.add_notice("Early call  +%d crystals" % bonus, color=UI_AMBER,
                            icon="icon_crystal", life=2.6)
        self.start_wave(self.wave + 1)

    # ================================================================= mining
    def find_mine_target(self):
        px, py = self.player.x, self.player.y
        mouse_node = self.world.node_at.get(self.hover_tile) if self.hover_tile else None
        best = None
        best_d = 1e9
        mrng = self.mine_range()
        for node in self.world.nodes:
            if node["charges"] <= 0:
                continue
            nx, ny = node["x"] + 0.5, node["y"] + 0.5
            d = math.hypot(nx - px, ny - py)
            if d > mrng:
                continue
            if node is mouse_node:
                return node
            if d < best_d:
                best_d = d
                best = node
        return best

    def try_dash(self):
        if self.state != "playing":
            return False
        mx, my = self._move_input()
        cd_mult = 0.75 if self.has_tech("pro_boots") else 1.0
        if self.player.start_dash(mx, my, cd_mult=cd_mult):
            self.audio.play("ui_switch", volume=0.75)
            self.burst(self.player.x, self.player.y, (190, 236, 255), 8, speed=58, size=2.5, life=0.3)
            return True
        return False

    def try_strike(self):
        if self.player.strike_cd > 0.0:
            return False
        px, py = self.player.x, self.player.y
        targets = [e for e in self.enemies if e.alive and math.hypot(e.x - px, e.y - py) <= STRIKE_RANGE]
        if not targets:
            return False
        self.player.strike_cd = STRIKE_COOLDOWN
        self.player.strike_anim = 0.18
        self.audio.play("hit", volume=0.9)
        s_dmg = int(round(STRIKE_DAMAGE * (1.6 if self.has_tech("pro_pick") else 1.0)))
        s_stun = STRIKE_STUN + (0.4 if self.has_tech("pro_pick") else 0.0)
        for e in targets:
            e.stun_t = max(e.stun_t, s_stun)
            dx, dy = e.x - px, e.y - py
            d = math.hypot(dx, dy) or 1.0
            nx, ny = e.x + dx / d * STRIKE_KNOCKBACK, e.y + dy / d * STRIKE_KNOCKBACK
            if self.world.in_bounds(int(nx), int(ny)) and not self.world.solid[int(ny)][int(nx)]:
                e.x, e.y = nx, ny
            e.hit(s_dmg, self, show_number=True, dmg_type="melee")
            self.burst(e.x, e.y, (255, 224, 130), 6, speed=52, size=2.4, life=0.32, y_off=-16)
        self.shake(2.5, 0.12)
        return True

    def update_mining(self, dt):
        self.mine_target = None
        if self.slot == 0:
            self.mine_target = self.find_mine_target()
        swing_input = (
            self.slot == 0
            and (self.space_held or (self.mouse_held and not self.hud.mouse_over_ui(self.mouse)))
        )
        want = self.mine_target is not None and not self.player.moving and swing_input
        if want:
            self.mine_cycle += dt
            frac = min(1.0, self.mine_cycle / MINE_HIT_TIME)
            self.player.mining = True
            self.player.mine_frame = 1 if frac > 0.68 else 0
            if self.mine_cycle >= MINE_HIT_TIME:
                self.mine_cycle = 0.0
                self.hit_node(self.mine_target)
        else:
            self.player.mining = False
            self.player.mine_frame = 0
            self.mine_cycle = 0.0
            if swing_input:
                self.try_strike()

    def hit_node(self, node):
        node["charges"] -= 1
        self.audio.play("mine")
        gain = CRYSTAL_PER_HIT + (2 if self.has_tech("econ_deep_veins") else 0)
        self.crystals += gain
        self.crystals_mined += gain
        self.stats["crystals_mined"] += gain
        self._check_achievements(save=False)
        self.hud.pulse_crystals()
        nx, ny = node["x"] + 0.5, node["y"] + 0.5
        self.add_float(nx, ny, "+%d" % gain, UI_CYAN, size=20, bold=True, y_off=-56)
        self.burst(nx, ny, (120, 236, 252), 7, speed=52, size=2.6, y_off=-24)
        if node["charges"] <= 0:
            node["charges"] = 0
            self.world.node_at.pop((node["x"], node["y"]), None)
            if node in self.world.nodes:
                self.world.nodes.remove(node)
            if node in self.world.props:
                self.world.props.remove(node)
            self.world.set_solid(node["x"], node["y"], False)
            respawn_t = NODE_RESPAWN_TIME_BLITZ if self.mode == MODE_BLITZ else NODE_RESPAWN_TIME_CAMPAIGN
            self.node_respawn_queue.append(respawn_t)
            self.burst(nx, ny, (160, 244, 255), 16, speed=78, size=3.0, y_off=-22)
            self.audio.play("deplete")
            self.hud.add_notice("Node depleted (regrows in %ds)" % int(respawn_t), color=UI_CYAN, icon="icon_crystal")
        else:
            node["sprite"] = "prop_crystal_%d" % node["charges"]

    # ================================================================== waves
    def start_wave(self, wave):
        self.wave = wave
        self.phase = "combat"
        self.wave_t = 0.0
        counts, hp_mult, flavour = level_wave_recipe(self.level_def, wave)
        self.wave_hp_mult = hp_mult
        order = []
        for k in ("green", "purple", "splitter", "armored", "healer", "shield", "warden", "bomber", "brute", "king", "overlord"):
            order += [k] * counts.get(k, 0)
        interval = max(0.28, 0.60 - wave * 0.018)
        t = 0.25
        self.pending = []
        for k in order:
            self.pending.append((t, k))
            t += interval * (2.2 if k == "king" else (1.5 if k == "brute" else 1.0))
        self.pending.sort(key=lambda p: p[0])
        self.wave_total = len(order)
        colour = (220, 140, 255) if "king" in counts else (UI_RED if wave >= 5 else UI_AMBER)
        self.audio.play("wave_start")
        self.hud.show_banner("WAVE %d" % wave, flavour, color=colour, life=2.5)
        self.hud.add_notice(flavour, color=colour, life=3.0)

    def spawn_enemy(self, kind):
        portals = self.world.portals
        if not portals:
            return
        portal = portals[self.spawn_idx % len(portals)]
        self.spawn_idx += 1
        ox = portal[0] + 0.5 + self.rng.uniform(-0.2, 0.2)
        oy = portal[1] + 0.5 + self.rng.uniform(-0.2, 0.2)
        if self.world.solid[int(oy)][int(ox)]:
            ox, oy = portal[0] + 0.5, portal[1] + 0.5
        e = Enemy(kind, ox, oy, self.wave_hp_mult, phase=self.rng.uniform(0.0, 4.0),
                  jitter=(self.rng.uniform(-0.15, 0.15), self.rng.uniform(-0.15, 0.15)),
                  speed_mult=self.enemy_speed_mult)
        self.enemies.append(e)
        self.burst(portal[0] + 0.5, portal[1] + 0.5, (196, 120, 244), 9,
                   speed=48, size=2.6, life=0.5, y_off=-8)
        if e.boss:
            self.audio.play("boss_roar")
            self.hud.show_banner("SLIME KING", "Defend the camp core!", color=(220, 140, 255), life=2.6)
            self.shake(7.0, 0.45)
        else:
            self.audio.play("spawn", volume=0.65)

    def wave_cleared(self):
        bonus = wave_bonus(self.wave)
        self.crystals += bonus
        self.waves_cleared += 1
        self.hud.pulse_crystals()
        self.hud.add_notice("Wave %d cleared  +%d crystals" % (self.wave, bonus),
                            color=UI_GREEN, icon="icon_crystal", life=3.6)
        if self.wave >= self.waves_to_win and not self.endless:
            stars = calc_stars(self.core_hp, self.core_max)
            self.last_stars = stars
            if stars > self.progress.get(self.level_def.id, 0):
                self.progress[self.level_def.id] = stars
            self._check_achievements(save=False)
            self._save_all()
            self.audio.play("victory")
            self.state = "victory"
            self.selected_tower = None
            self.player.mining = False
            return
        if self.has_tech("def_auto_repair"):
            for t in self.towers:
                if t.alive and t.hp < t.max_hp:
                    t.hp = min(t.max_hp, t.hp + max(1, int(round(t.max_hp * 0.12))))
        if self.has_tech("pro_magnet") and self.core_hp < self.core_max:
            self.core_hp = min(self.core_max, self.core_hp + 10)
        self.audio.play("wave_clear")
        self.phase = "build"
        self.phase_t = self.build_time

    # ============================================================== tower fire
    def path_to_tower(self, px, py, tower):
        """BFS waypoints from a slime's tile to a tower (slimes can step onto the tower tile)."""
        w = self.world
        n = w.size
        start = (int(px), int(py))
        goal = (tower.x, tower.y)
        if start == goal:
            return []
        prev = {start: None}
        dq = deque([start])
        while dq:
            cur = dq.popleft()
            if cur == goal:
                break
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cur[0] + dx, cur[1] + dy
                if not (0 <= nx < n and 0 <= ny < n) or (nx, ny) in prev:
                    continue
                if (nx, ny) != goal and not w.walkable(nx, ny):
                    continue
                prev[(nx, ny)] = cur
                dq.append((nx, ny))
        if goal not in prev:
            return None
        path = []
        cur = goal
        while cur != start:
            path.append(cur)
            cur = prev[cur]
        path.reverse()
        return path

    def nearest_tower(self, x, y):
        best = None
        best_d = 1e9
        for t in self.towers:
            if not t.alive:
                continue
            d = math.hypot(t.x + 0.5 - x, t.y + 0.5 - y)
            if d < best_d:
                best_d = d
                best = t
        return best

    def pick_enemy(self, x, y, rng):
        best = None
        best_d = 1e9
        for e in self.enemies:
            if not e.alive:
                continue
            d = math.hypot(e.x - x, e.y - y)
            if d <= rng and d < best_d:
                best_d = d
                best = e
        return best

    def pick_mortar_target(self, x, y, rng):
        core = (self.world.core[0] + 0.5, self.world.core[1] + 0.5)
        best = None
        best_d = 1e9
        for e in self.enemies:
            if not e.alive:
                continue
            if math.hypot(e.x - x, e.y - y) > rng:
                continue
            dc = math.hypot(e.x - core[0], e.y - core[1])
            if dc < best_d:
                best_d = dc
                best = e
        return best

    def enemies_in_range(self, x, y, rng):
        out = []
        for e in self.enemies:
            if e.alive and math.hypot(e.x - x, e.y - y) <= rng:
                out.append(e)
        return out

    def spawn_arrow(self, tower, target):
        cx, cy = tower.x + 0.5, tower.y + 0.5
        self.audio.play("arrow")
        dmg = tower.stat("damage") * (1.20 if self.has_tech("wpn_fletching") else 1.0)
        self.arrows.append(Arrow(cx, cy, target, dmg))
        self.burst(cx, cy, (255, 236, 180), 3, speed=26, size=1.8, life=0.22, y_off=-32)

    def cast_frost(self, tower, hits):
        cx, cy = tower.x + 0.5, tower.y + 0.5
        self.audio.play("frost")
        self.effects.append(Effect(cx, cy, "fx_frost", fps=14.0, ground=True))
        fm = 1.25 if self.has_tech("wpn_frost") else 1.0
        dmg = tower.stat("damage") * fm
        slow_t = tower.stat("slow_time") * fm
        for e in hits:
            if e.alive:
                e.slow_t = max(e.slow_t, slow_t)
                e.hit(dmg, self, dmg_type="frost")
                self.burst(e.x, e.y, (170, 240, 255), 3, speed=30, size=1.8, life=0.3, y_off=-16)

    def pick_strongest(self, x, y, rng):
        best = None
        best_hp = -1
        for e in self.enemies:
            if e.alive and math.hypot(e.x - x, e.y - y) <= rng:
                if e.hp > best_hp:
                    best_hp = e.hp
                    best = e
        return best

    def fire_laser(self, tower, target):
        if tower.laser_target is target:
            tower.laser_ramp = min(2.4, tower.laser_ramp + 0.14)
        else:
            tower.laser_target = target
            tower.laser_ramp = 1.0
        dmg = tower.stat("damage") * tower.laser_ramp
        target.hit(dmg, self, show_number=(tower.laser_ramp >= 1.5), dmg_type="magic")
        self.burst(target.x, target.y, (255, 130, 200), 2, speed=28, size=1.8, life=0.18, y_off=-18)

    def trigger_trap(self, tower, hits):
        dmg = tower.stat("damage")
        for e in hits:
            if e.alive:
                e.slow_t = max(e.slow_t, 0.7)
                e.hit(dmg, self, dmg_type="splash")
                self.burst(e.x, e.y, (255, 148, 62), 2, speed=24, size=2.0, life=0.22, y_off=-10)

    def overlord_summon(self, boss):
        self.audio.play("spawn", volume=0.7)
        self._spawn_mini_cluster(boss.x, boss.y, 2, radius=0.65)
        self.burst(boss.x, boss.y, (255, 118, 198), 10, speed=50, size=2.5, life=0.4, y_off=-18)

    def spawn_mortar(self, tower, target):
        cx, cy = tower.x + 0.5, tower.y + 0.5
        self.audio.play("mortar_fire")
        self.shells.append(MortarShell(cx, cy, target.x, target.y,
                                       tower.stat("damage"), tower.stat("splash")))
        self.burst(cx, cy, (255, 186, 96), 5, speed=35, size=2.2, life=0.35, y_off=-38)

    def explode(self, tx, ty, damage, splash):
        self.audio.play("explosion")
        self.effects.append(Effect(tx, ty, "fx_explosion", fps=18.0, ground=False, z=14))
        self.shake(5.0, 0.22)
        self.burst(tx, ty, (255, 170, 76), 16, speed=90, size=3.2, life=0.55, y_off=-14)
        self.burst(tx, ty, (255, 238, 186), 8, speed=55, size=2.2, life=0.45, y_off=-14)
        for e in list(self.enemies):
            if e.alive and math.hypot(e.x - tx, e.y - ty) <= splash:
                e.hit(damage, self, show_number=True, dmg_type="splash")

    def cast_lightning(self, tower, first_target):
        cx, cy = tower.x + 0.5, tower.y + 0.5
        dmg = tower.stat("damage")
        max_chains = int(tower.stat("chain"))
        chain_rng = 2.65
        hit_list = []
        points = [(cx, cy)]
        cur = first_target
        cur_dmg = dmg
        for _ in range(max_chains):
            if cur is None or not cur.alive:
                break
            hit_list.append(cur)
            points.append((cur.x, cur.y))
            cur.hit(cur_dmg, self, show_number=True, dmg_type="magic")
            self.burst(cur.x, cur.y, (130, 236, 255), 5, speed=46, size=2.2, life=0.28, y_off=-18)
            # jump to closest un-hit alive enemy
            nxt = None
            nxt_d = chain_rng
            for e in self.enemies:
                if e.alive and e not in hit_list:
                    d = math.hypot(e.x - cur.x, e.y - cur.y)
                    if d <= nxt_d:
                        nxt_d = d
                        nxt = e
            cur = nxt
            cur_dmg = max(1, int(round(cur_dmg * 0.78)))
        self.audio.play("frost", volume=0.7)
        self.arcs.append(LightningArc(points, life=0.22, color=(120, 232, 255)))

    def harvest_crystals(self, tower):
        amt = int(tower.stat("yield"))
        self.crystals += amt
        self.crystals_mined += amt
        self.hud.pulse_crystals()
        cx, cy = tower.x + 0.5, tower.y + 0.5
        self.add_float(cx, cy, "+%d" % amt, UI_CYAN, size=18, bold=True, y_off=-52)
        self.burst(cx, cy, (120, 236, 255), 6, speed=40, size=2.2, life=0.35, y_off=-26)

    def healer_pulse(self, healer):
        amt = healer.defn["heal_amount"]
        hrng = healer.defn["heal_range"]
        healed = 0
        for e in self.enemies:
            if e.alive and e is not healer and e.hp < e.max_hp:
                if math.hypot(e.x - healer.x, e.y - healer.y) <= hrng:
                    e.hp = min(e.max_hp, e.hp + amt)
                    self.burst(e.x, e.y, (110, 244, 184), 4, speed=26, size=2.0, life=0.35, y_off=-16)
                    healed += 1
        if healed:
            self.burst(healer.x, healer.y, (110, 244, 184), 6, speed=38, size=2.4, life=0.4, y_off=-16)

    # ================================================================= damage
    def damage_core(self, amount, enemy):
        if self.state != "playing":
            return
        self.core_hp = max(0, self.core_hp - amount)
        self.core_flash = 0.18
        self.audio.play("core_hit")
        cx, cy = self.world.core[0] + 0.5, self.world.core[1] + 0.5
        self.add_float(cx, cy, "-%d" % amount, UI_RED, size=20, bold=True, y_off=-62)
        self.burst(cx, cy, (255, 130, 90), 5, speed=45, size=2.4, life=0.4, y_off=-26)
        self.shake(3.0, 0.16)
        if self.core_hp <= 0:
            if self.mode == MODE_BLITZ:
                self._record_blitz_result(cleared=False)
            self.audio.play("gameover")
            self.state = "gameover"
            self.selected_tower = None
            self.player.mining = False
            self.shake(11.0, 0.7)
            self.burst(cx, cy, (255, 140, 80), 30, speed=120, size=3.4, life=0.8, y_off=-24)

    def damage_tower(self, tower, amount, enemy):
        if not tower.alive:
            return
        tower.hp -= amount
        tower.flash_t = 0.14
        self.audio.play("tower_hit")
        self.burst(tower.x + 0.5, tower.y + 0.5, (255, 180, 140), 3, speed=40,
                   size=2.0, life=0.3, y_off=-26)
        if tower.hp <= 0:
            self.remove_tower(tower, destroyed=True)

    def remove_tower(self, tower, destroyed):
        tower.alive = False
        self.tower_stamp += 1
        if tower in self.towers:
            self.towers.remove(tower)
        if self.selected_tower is tower:
            self.selected_tower = None
        self.world.set_solid(tower.x, tower.y, False)
        if destroyed:
            self.audio.play("tower_down")
            self.world.props.append({"kind": "prop", "x": tower.x, "y": tower.y, "sprite": "bld_rubble"})
            cx, cy = tower.x + 0.5, tower.y + 0.5
            self.burst(cx, cy, (160, 160, 172), 16, speed=80, size=3.0)
            self.burst(cx, cy, (255, 160, 90), 8, speed=60, size=2.4)
            self.hud.add_notice("%s destroyed!" % tower.defn["name"], color=UI_RED)

    def on_enemy_killed(self, enemy):
        self.kills += 1
        self.stats["kills"] += 1
        if enemy.boss:
            self.stats["bosses_killed"] += 1
        self._check_achievements(save=False)
        self.audio.play("squish")
        self.crystals += enemy.reward
        ess = int(enemy.defn.get("essence", 0))
        if ess > 0:
            if self.has_tech("econ_essence"):
                ess = max(ess + 1, int(round(ess * 1.5)))
            self.essence += ess
            self.add_float(enemy.x, enemy.y, "+%dE" % ess, UI_ESSENCE, size=15, bold=True, y_off=-48)
        self.hud.pulse_crystals()
        self.add_float(enemy.x, enemy.y, "+%d" % enemy.reward, UI_CYAN, size=18, bold=True, y_off=-32)
        base, dark, light = SLIME_COLORS[enemy.kind]
        n = 26 if enemy.boss else 12
        self.burst(enemy.x, enemy.y, base, n, speed=95 if enemy.boss else 70,
                   size=3.4 if enemy.boss else 2.8, life=0.6, y_off=-18)
        self.burst(enemy.x, enemy.y, light, max(3, n // 2), speed=60, size=2.2, life=0.45, y_off=-18)
        if enemy.defn.get("explode_on_death"):
            self.effects.append(Effect(enemy.x, enemy.y, "fx_explosion", fps=18.0, ground=False, z=10))
            for t in list(self.towers):
                if t.alive and not t.defn.get("walkable") and math.hypot(t.x + 0.5 - enemy.x, t.y + 0.5 - enemy.y) <= 1.6:
                    self.damage_tower(t, 28, enemy)
        if enemy.boss:
            self.audio.play("boss_slain")
            self.hud.show_banner("%s SLAIN" % enemy.defn["name"].upper(), "+%d crystals" % enemy.reward,
                                 color=UI_GOLD, life=2.4)
            self.shake(9.0, 0.5)
        split_n = enemy.defn.get("split_count", 0)
        if split_n > 0:
            self._spawn_mini_cluster(enemy.x, enemy.y, split_n, radius=0.28)

    # ============================================================= fx helpers
    def add_float(self, wx, wy, text, color=UI_TEXT, size=18, bold=False, life=0.95,
                  rise=26.0, y_off=-34.0):
        ix, iy = self.to_iso(wx, wy)
        self.floats.append(FloatText(ix, iy + y_off, text, color, life, size, bold, rise))

    def burst(self, wx, wy, color, count, speed=60.0, size=2.8, life=0.55, y_off=-16.0, g=150.0):
        ix, iy = self.to_iso(wx, wy)
        iy += y_off
        r = self.rng
        for _ in range(count):
            ang = r.uniform(0.0, math.tau)
            sp = r.uniform(0.35, 1.0) * speed
            vx = math.cos(ang) * sp
            vy = math.sin(ang) * sp * 0.62 - speed * 0.5
            shade = r.uniform(0.82, 1.12)
            col = tuple(max(0, min(255, int(c * shade))) for c in color[:3])
            self.particles.append(Particle(
                ix + r.uniform(-3, 3), iy + r.uniform(-3, 3), vx, vy,
                life * r.uniform(0.7, 1.2), col, size * r.uniform(0.7, 1.25), g,
            ))

    def shake(self, amp, dur):
        if dur < self.shake_t and amp <= self.shake_amp:
            return
        self.shake_amp = amp
        self.shake_dur = max(dur, 1e-3)
        self.shake_t = dur

    def update_shake(self, dt):
        if self.shake_t > 0:
            self.shake_t -= dt
            if self.shake_t <= 0:
                self.shake_t = 0.0
                self.shake_x = self.shake_y = 0.0
            else:
                amp = self.shake_amp * (self.shake_t / self.shake_dur)
                self.shake_x = self.rng.uniform(-amp, amp)
                self.shake_y = self.rng.uniform(-amp, amp)
        else:
            self.shake_x = self.shake_y = 0.0

    # ================================================================ camera
    def cam_target(self):
        ix, iy = self.to_iso(self.player.x, self.player.y)
        tx = WIDTH / 2.0 - ix
        ty = HEIGHT / 2.0 - 46.0 - iy
        n = self.world.size
        max_ix = n * HALF_W
        max_iy = n * HALF_H * 2
        tx = max(WIDTH - max_ix, min(tx, max_ix))
        ty = max(HEIGHT - max_iy - 60.0, min(ty, 28.0))
        return tx, ty

    def _title_cam(self):
        cx, cy = self.world.core
        ix, iy = self.to_iso(cx + 0.5, cy + 0.5)
        return WIDTH / 2.0 - ix, HEIGHT / 2.0 - iy

    def snap_camera(self):
        if self.state in ("title", "level_select", "blitz_select", "tech_tree", "achievements"):
            self.cam_x, self.cam_y = self._title_cam()
        else:
            self.cam_x, self.cam_y = self.cam_target()

    def update_camera(self, dt):
        if self.state in ("title", "level_select", "blitz_select", "tech_tree", "achievements"):
            bx, by = self._title_cam()
            tx = bx + math.sin(self.anim_time * 0.33) * 30.0
            ty = by + math.cos(self.anim_time * 0.25) * 10.0
            k = 1.0 - math.exp(-2.0 * dt)
        else:
            tx, ty = self.cam_target()
            k = 1.0 - math.exp(-6.5 * dt)
        self.cam_x += (tx - self.cam_x) * k
        self.cam_y += (ty - self.cam_y) * k

    # ================================================================== music
    def _is_intense_music(self):
        if any(e.boss and e.alive for e in self.enemies):
            return True
        if self.mode == MODE_BLITZ:
            return self.blitz_tier >= 4 or self.blitz_remaining <= 60.0
        # Campaign: last 2 waves of the level or Endless mode
        return self.endless or (self.waves_to_win > 0 and self.wave >= max(2, self.waves_to_win - 1))

    def _sync_music(self):
        st = self.state
        if st == "paused":
            self.audio.set_music_volume(0.24)
            return
        if st in ("title", "level_select", "blitz_select", "tech_tree", "achievements"):
            want = "title"
            gain = self.audio.MUSIC_GAIN
        elif st == "playing":
            intense = self._is_intense_music()
            want = "boss" if intense else "gameplay"
            gain = min(1.0, self.audio.MUSIC_GAIN * 1.15) if intense else self.audio.MUSIC_GAIN
        else:  # victory / gameover: let the jingle breathe
            if self.audio.current_track is not None:
                self.audio.stop_music(450)
            return
        if want != self.audio.current_track:
            self.audio.play_music(want)
        else:
            self.audio.set_music_volume(gain)

    # ================================================================= update
    def update(self, dt):
        self.anim_time += dt
        if dt > 0.0:
            self._fps_accum += dt
            self._fps_frames += 1
            if self._fps_accum >= 0.25:
                self.fps_display = self._fps_frames / self._fps_accum
                self.frame_ms = (self._fps_accum / self._fps_frames) * 1000.0
                self._fps_accum = 0.0
                self._fps_frames = 0
        self.hud.update(dt)
        if self.state == "playing":
            self.update_playing(dt)
        elif self.state != "paused":
            self.update_ambient(dt)
        if self.state != "paused":
            self.update_camera(dt)
        self._update_cursor()
        self._sync_music()

    def update_ambient(self, dt):
        for fx in self.effects:
            if fx.alive:
                fx.update(dt)
        self.effects = [fx for fx in self.effects if fx.alive]
        self.particles = [p for p in self.particles if p.update(dt)]
        self.floats = [f for f in self.floats if f.update(dt)]
        self.arcs = [a for a in self.arcs if a.update(dt)]
        if self.core_flash > 0:
            self.core_flash = max(0.0, self.core_flash - dt)
        self.update_shake(dt)

    def update_playing(self, dt):
        self.play_time += dt
        self.hover_tile = self.tile_under_mouse()

        # 1) movement
        mx, my = self._move_input()
        self.player.update(self, mx, my, dt)
        if self.player.moving:
            self.step_t += dt
            if self.step_t >= 0.235:
                self.step_t -= 0.235
                self.audio.play("step")
        else:
            self.step_t = 0.0

        # 2) mining + crystal node regrowth
        self.update_mining(dt)
        if self.node_respawn_queue:
            next_q = []
            for t_left in self.node_respawn_queue:
                t_left -= dt
                if t_left <= 0.0:
                    nd = self.world.spawn_crystal_node(self.rng, avoid_pos=(self.player.x, self.player.y))
                    if nd is not None:
                        self.burst(nd["x"] + 0.5, nd["y"] + 0.5, (140, 244, 255), 14,
                                   speed=64, size=2.8, life=0.6, y_off=-22)
                        self.hud.add_notice("A crystal node regrew!", color=UI_CYAN,
                                            icon="icon_crystal", life=3.0)
                else:
                    next_q.append(t_left)
            self.node_respawn_queue = next_q

        # 5-pre) tower buff aura from player proximity
        px, py = self.player.x, self.player.y
        arng = self.aura_range()
        for t in self.towers:
            t.buffed = math.hypot(t.x + 0.5 - px, t.y + 0.5 - py) <= arng

        # 3) wave pacing / blitz clock
        if self.mode == MODE_BLITZ:
            self._update_blitz(dt)
            if self.state != "playing":
                self.update_ambient(dt)
                return
        elif self.phase == "build":
            self.phase_t -= dt
            if self.phase_t <= 0:
                self.start_wave(self.wave + 1)
        else:
            self.wave_t += dt
            while self.pending and self.pending[0][0] <= self.wave_t:
                _, kind = self.pending.pop(0)
                self.spawn_enemy(kind)

        # 4) enemies
        for e in list(self.enemies):
            if e.alive:
                e.update(dt, self)
        if self.state != "playing":
            self.update_ambient(dt)
            return

        # 5) towers
        for t in list(self.towers):
            if t.alive:
                t.update(dt, self)

        # 6) projectiles
        for a in self.arrows:
            if a.alive:
                a.update(dt, self)
        for s in self.shells:
            if s.alive:
                s.update(dt, self)

        # 7) cleanup + fx
        self.arrows = [a for a in self.arrows if a.alive]
        self.shells = [s for s in self.shells if s.alive]
        self.enemies = [e for e in self.enemies if e.alive]
        for fx in self.effects:
            if fx.alive:
                fx.update(dt)
        self.effects = [fx for fx in self.effects if fx.alive]
        self.particles = [p for p in self.particles if p.update(dt)]
        self.floats = [f for f in self.floats if f.update(dt)]
        self.arcs = [a for a in self.arcs if a.update(dt)]
        if self.core_flash > 0:
            self.core_flash = max(0.0, self.core_flash - dt)
        self.update_shake(dt)

        # 8) wave cleared?
        if self.mode == MODE_CAMPAIGN and self.phase == "combat" and not self.pending and not self.enemies:
            self.wave_cleared()

    def _update_blitz(self, dt):
        bp = self.blitz_preset
        self.blitz_elapsed += dt
        self.blitz_remaining = max(0.0, bp.duration - self.blitz_elapsed)

        interval, hp_mult, tier, label, weights = blitz_stage_info(bp, self.blitz_elapsed)
        self.wave_hp_mult = hp_mult
        if tier > self.blitz_tier:
            self.blitz_tier = tier
            self.blitz_tier_label = label
            col = UI_RED if tier >= 4 else (UI_AMBER if tier >= 2 else UI_GREEN)
            self.audio.play("wave_start")
            self.hud.show_banner("TIER %d · %s" % (tier, label),
                                 "Spawns are accelerating!", color=col, life=2.2)
            self.hud.add_notice("%s has begun!" % label.title(), color=col, life=3.0)

        # passive crystal trickle so players keep building during the rush
        self.blitz_trickle_t -= dt
        if self.blitz_trickle_t <= 0.0:
            self.blitz_trickle_t += bp.trickle_interval
            self.crystals += bp.crystal_trickle
            self.hud.pulse_crystals()

        # timed Slime King spawns
        while self.blitz_boss_queue and self.blitz_elapsed >= self.blitz_boss_queue[0]:
            self.blitz_boss_queue.pop(0)
            self.spawn_enemy("king")

        # continuous weighted slime spawns
        self.blitz_spawn_t -= dt
        if self.blitz_spawn_t <= 0.0:
            self.blitz_spawn_t += max(0.35, interval)
            kinds = [k for k, _ in weights]
            ws = [w for _, w in weights]
            kind = self.rng.choices(kinds, weights=ws, k=1)[0]
            self.spawn_enemy(kind)

        # victory when countdown hits 0:00
        if self.blitz_remaining <= 0.0:
            self._record_blitz_result(cleared=True)
            self.audio.play("victory")
            self.state = "victory"
            self.selected_tower = None
            self.player.mining = False

    # ================================================================= render
    def _draw_animated_fire(self, screen, sx, sy, scale=1.0, phase=0.0):
        """Draw flickering flame tongues, warm pulsing glow, and rising sparks.

        Works identically over both the built-in spritesheet and custom high-res sheets.
        """
        t = self.anim_time + phase
        flick1 = math.sin(t * 11.3) * 0.5 + math.sin(t * 17.7) * 0.5
        flick2 = math.sin(t * 8.9 + 1.4) * 0.5 + math.cos(t * 15.1) * 0.5
        pulse = 0.88 + 0.12 * math.sin(t * 7.2)

        # warm radial ground glow (cached SRCALPHA surface)
        gw = int(round(78 * scale * pulse))
        gh = int(round(40 * scale * pulse))
        if gw > 4 and gh > 4:
            glow = pygame.Surface((gw, gh), pygame.SRCALPHA)
            pygame.draw.ellipse(glow, (255, 146, 48, 42), (0, 0, gw, gh))
            pygame.draw.ellipse(glow, (255, 200, 92, 34), (gw // 5, gh // 5, gw * 3 // 5, gh * 3 // 5))
            screen.blit(glow, (round(sx - gw / 2), round(sy - gh / 2 + 2 * scale)))

        # animated flickering flame overlay (outer orange -> mid amber -> inner core)
        fx = pygame.Surface((int(56 * scale), int(64 * scale)), pygame.SRCALPHA)
        cx = fx.get_width() / 2.0
        by = fx.get_height() - 10 * scale

        def flame_poly(ox, h, w, sway, color, alpha=215):
            tip_x = cx + ox + sway * scale
            tip_y = by - h * scale
            pts = [
                (cx + ox - w * scale, by),
                (cx + ox - w * 1.15 * scale, by - h * 0.42 * scale),
                (tip_x, tip_y),
                (cx + ox + w * 1.15 * scale, by - h * 0.42 * scale),
                (cx + ox + w * scale, by),
            ]
            pygame.draw.polygon(fx, (*color, alpha), pts)

        # side licks
        flame_poly(-6 * scale, 18 + flick2 * 5, 5.5, -2.5 + flick1 * 2.5, (255, 108, 36), 195)
        flame_poly(6 * scale, 16 - flick1 * 4, 5.2, 2.2 + flick2 * 2.5, (255, 118, 38), 195)
        # main tongue
        flame_poly(0, 29 + flick1 * 6.5, 9.5, flick2 * 3.8, (255, 148, 44), 210)
        flame_poly(0, 21 + flick2 * 4.5, 6.2, flick1 * 2.6, (255, 206, 76), 225)
        flame_poly(0, 12 + flick1 * 3.0, 3.6, flick2 * 1.5, (255, 248, 206), 235)

        screen.blit(fx, (round(sx - fx.get_width() / 2), round(sy - by + 1 * scale - 10 * scale)))

        # rising drifting embers/sparks
        for i in range(4):
            prog = (t * 0.85 + i * 0.25) % 1.0
            ex = sx + math.sin(t * 5.2 + i * 2.1) * (8.0 + prog * 6.0) * scale
            ey = sy - (10.0 + prog * 40.0) * scale
            alpha = int(220 * (1.0 - prog))
            r = max(1, int(round((2.4 - prog * 1.2) * scale)))
            if alpha > 20:
                sp = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
                pygame.draw.circle(sp, (255, 224 if i % 2 == 0 else 156, 92, alpha), (r + 1, r + 1), r)
                screen.blit(sp, (round(ex - r - 1), round(ey - r - 1)))

    def _tile_highlight(self, tx, ty, fill, line):
        sx, sy = self.to_screen(tx + 0.5, ty + 0.5)
        draw_diamond_tile(self._draw_target, (sx, sy), fill=fill, line=line, width=2)

    def draw_range(self, wx, wy, radius, fill=(140, 220, 255, 24), line=(150, 226, 255, 150), width=2):
        rx = radius * HALF_W * 1.4142
        ry = radius * HALF_H * 1.4142
        key = (round(rx), round(ry), fill, line, width)
        surf = self.range_cache.get(key)
        if surf is None:
            surf = pygame.Surface((int(rx * 2) + 6, int(ry * 2) + 6), pygame.SRCALPHA)
            rect = pygame.Rect(3, 3, int(rx * 2), int(ry * 2))
            if fill:
                pygame.draw.ellipse(surf, fill, rect)
            if line:
                pygame.draw.ellipse(surf, line, rect, width)
            self.range_cache[key] = surf
        sx, sy = self.to_screen(wx, wy)
        self._draw_target.blit(surf, (round(sx - surf.get_width() / 2), round(sy - surf.get_height() / 2)))

    def _hp_bar(self, screen, cx, y, w, frac, color):
        x = round(cx - w / 2)
        y = round(y)
        pygame.draw.rect(screen, (10, 14, 26), (x - 1, y - 1, w + 2, 7), border_radius=3)
        pygame.draw.rect(screen, (42, 52, 78), (x, y, w, 5), border_radius=2)
        frac = max(0.0, min(1.0, frac))
        if frac > 0:
            fw = max(2, int(w * frac))
            pygame.draw.rect(screen, color, (x, y, fw, 5), border_radius=2)

    def _lunge_offset(self, e):
        cx, cy = self.world.core[0] + 0.5, self.world.core[1] + 0.5
        dx, dy = cx - e.x, cy - e.y
        d = math.hypot(dx, dy) or 1.0
        k = max(0.0, e.lunge_t / 0.2) * 4.0
        sdx = (dx - dy) / d
        sdy = (dx + dy) * 0.5 / d
        return sdx * k, sdy * k

    def draw(self):
        use_zoom = abs(self.zoom - 1.0) > 1e-4
        screen = self.world_surf if use_zoom else self.screen
        self._draw_target = screen
        frames = self.sheet
        screen.fill(OCEAN_DEEP)
        camx = self.cam_x + self.shake_x
        camy = self.cam_y + self.shake_y
        world = self.world
        n = world.size
        playing = self.state == "playing"

        # ---------------------------------------------------------- terrain
        water_idx = self._water_frame_index()
        water_pair = self.water_cycle[water_idx]
        for ty in range(n):
            for tx in range(n):
                sx = (tx - ty) * HALF_W + camx
                sy = (tx + ty + 1) * HALF_H + camy
                if sx < -68 or sx > WIDTH + 68 or sy < -16 or sy > HEIGHT + 52:
                    continue
                if world.grid[ty][tx] == S.WATER:
                    _phase, flip = world.water_info.get((tx, ty), (0, False))
                    img = water_pair[1 if flip else 0]
                else:
                    img = frames[world.tile_sprite(tx, ty, self.anim_time)]
                screen.blit(img, (round(sx - 32), round(sy - 48)))

        # ------------------------------------------------- ground overlays
        if self.state in ("playing", "paused"):
            if self.selected_tower is not None and self.selected_tower.alive:
                t = self.selected_tower
                self.draw_range(t.x + 0.5, t.y + 0.5, t.stat("range"),
                                fill=(140, 220, 255, 22), line=(150, 226, 255, 150))
            if playing:
                if any(t.buffed for t in self.towers):
                    self.draw_range(self.player.x, self.player.y, AURA_RANGE,
                                    fill=(255, 214, 96, 18), line=(255, 214, 96, 120), width=1)
                if self.slot == 0:
                    self.draw_range(self.player.x, self.player.y, MINE_RANGE,
                                    fill=None, line=(255, 208, 120, 52), width=1)
                ht = self.hover_tile
                if ht is not None:
                    tx, ty = ht
                    if self.slot == 0:
                        node = world.node_at.get(ht)
                        if node is not None:
                            d = math.hypot(tx + 0.5 - self.player.x, ty + 0.5 - self.player.y)
                            col = (110, 232, 252) if d <= MINE_RANGE else (168, 178, 204)
                            self._tile_highlight(tx, ty, col + (44,), col + (235,))
                        tw = self.tower_at(tx, ty)
                        if tw is not None:
                            self._tile_highlight(tx, ty, (255, 208, 120, 40), (255, 208, 120, 225))
                    elif SLOTS[self.slot]["kind"] == "build":
                        ok, afford = self._build_check(tx, ty)
                        if ok:
                            col = (118, 232, 140) if afford else (255, 196, 90)
                        else:
                            col = (255, 108, 116)
                        self._tile_highlight(tx, ty, col + (64,), col + (240,))
                        rng = BUILD_DEFS[SLOTS[self.slot]["id"]]["range"][0]
                        self.draw_range(tx + 0.5, ty + 0.5, rng, fill=(255, 255, 255, 14),
                                        line=col + (160,), width=2)
                if self.slot == 0 and self.mine_target is not None:
                    node = self.mine_target
                    if ht != (node["x"], node["y"]):
                        self._tile_highlight(node["x"], node["y"], (255, 208, 120, 26),
                                             (255, 208, 120, 190))
        # ground-level fx (frost pulse rings)
        for fx in self.effects:
            if fx.ground:
                sx, sy = self.to_screen(fx.x, fx.y)
                screen.blit(frames[fx.frame_name()], (round(sx - 32), round(sy - 32)))

        # ------------------------------------------------------- renderables
        items = []
        for p in world.props:
            items.append((p["x"] + p["y"] + 1.0, 0, "prop", p))
        for t in self.towers:
            items.append((t.x + t.y + 1.0, 1, "tower", t))
        cx_i, cy_i = world.core
        items.append((cx_i + cy_i + 1.0, 1, "core", None))
        items.append((self.player.x + self.player.y, 2, "player", None))
        for e in self.enemies:
            if e.alive:
                items.append((e.x + e.y, 2, "enemy", e))
        items.sort(key=lambda it: (it[0], it[1]))

        for _, _, kind, obj in items:
            if kind == "prop":
                p = obj
                sx, sy = self.to_screen(p["x"] + 0.5, p["y"] + 0.5)
                screen.blit(frames[p["sprite"]], (round(sx - 32), round(sy - 48)))
            elif kind == "tower":
                t = obj
                name = t.sprite_name()
                sx, sy = self.to_screen(t.x + 0.5, t.y + 0.5)
                if t.buffed and t.kind != "wall":
                    pygame.draw.ellipse(screen, (255, 218, 108, 185),
                                        (round(sx - 24), round(sy - 12), 48, 22), 2)
                img = self.flash[name] if t.flash_t > 0 else frames[name]
                if t.building:
                    self._tile_highlight(t.x, t.y, (255, 196, 84, 34), (255, 196, 84, 190))
                    ghost = img.copy()
                    ghost.set_alpha(150)
                    screen.blit(ghost, (round(sx - 32), round(sy - 48)))
                    self._hp_bar(screen, sx, sy - 58, 40, t.build_progress, UI_AMBER)
                else:
                    screen.blit(img, (round(sx - 32), round(sy - 48)))
                if t.kind == "trap" and not t.building:
                    self._draw_animated_fire(screen, sx, sy + 6, scale=0.45 + 0.1 * t.level,
                                             phase=(t.x * 1.7 + t.y * 2.3))
                if t.hp < t.max_hp:
                    self._hp_bar(screen, sx, sy - 50, 38, t.hp / t.max_hp, UI_GREEN)
            elif kind == "core":
                name = "bld_camp" if self.core_hp > 0 else "bld_camp_out"
                sx, sy = self.to_screen(cx_i + 0.5, cy_i + 0.5)
                img = self.flash[name] if (self.core_flash > 0 and self.core_hp > 0) else frames[name]
                screen.blit(img, (round(sx - 32), round(sy - 48)))
                if self.core_hp > 0:
                    self._draw_animated_fire(screen, sx, sy + 3, scale=1.0, phase=0.0)
            elif kind == "player":
                name = self.player.sprite_name()
                sx, sy = self.to_screen(self.player.x, self.player.y)
                screen.blit(frames[name], (round(sx - 32), round(sy - 48)))
            else:  # enemy
                e = obj
                d = e.defn
                idx = int(e.anim_t) % 4
                name = "%s_%d" % (d["prefix"], idx)
                sx, sy = self.to_screen(e.x, e.y)
                hop = -d.get("hop", 0.0) if idx == 2 else 0.0
                if e.lunge_t > 0:
                    lx, ly = self._lunge_offset(e)
                    sx += lx
                    sy += ly
                img = self.flash[name] if e.flash_t > 0 else frames[name]
                screen.blit(img, (round(sx - 32), round(sy - 48 + hop)))
                if e.slow_t > 0:
                    pygame.draw.ellipse(screen, (130, 226, 250),
                                        (round(sx - 19), round(sy - 9), 38, 18), 2)
                if e.stun_t > 0:
                    pygame.draw.ellipse(screen, (255, 226, 98),
                                        (round(sx - 13), round(sy - 44 + hop), 26, 8), 2)
                if e.hp < e.max_hp:
                    h = 64 if e.boss else (54 if e.kind == "brute" else 40)
                    w = 64 if e.boss else 36
                    self._hp_bar(screen, sx, sy - h, w, e.hp / e.max_hp, UI_RED)

        # -------------------------------------------------------- projectiles
        for a in self.arrows:
            if not a.alive:
                continue
            sx, sy = self.to_screen(a.x, a.y)
            key = int(round(a.angle / 10.0)) * 10
            img = self.arrow_cache.get(key)
            if img is None:
                img = pygame.transform.rotozoom(frames["proj_arrow"], key, 1.0)
                self.arrow_cache[key] = img
            screen.blit(img, img.get_rect(center=(round(sx), round(sy - 20))))
        for s in self.shells:
            if not s.alive:
                continue
            gx, gy = s.current()
            sx, sy = self.to_screen(gx, gy)
            t = min(1.0, max(0.0, s.t))
            arc = math.sin(t * math.pi) * 78.0
            screen.blit(self.mortar_shadow, (round(sx - 12), round(sy - 6)))
            img = frames["proj_mortar"]
            screen.blit(img, img.get_rect(center=(round(sx), round(sy - arc - 8))))

        # ---------------------------------------------------------- air fx
        for fx in self.effects:
            if not fx.ground:
                sx, sy = self.to_screen(fx.x, fx.y)
                screen.blit(frames[fx.frame_name()], (round(sx - 32), round(sy - 32 - fx.z)))

        # -------------------------------------------------------- build ghost
        if playing and self.slot > 0 and self.hover_tile is not None:
            sd = SLOTS[self.slot]
            if sd["kind"] == "build" and world.in_bounds(*self.hover_tile):
                tx, ty = self.hover_tile
                sx, sy = self.to_screen(tx + 0.5, ty + 0.5)
                ghost = frames[BUILD_DEFS[sd["id"]]["sprite"][0]].copy()
                ghost.set_alpha(165)
                screen.blit(ghost, (round(sx - 32), round(sy - 48)))
                ok, afford = self._build_check(tx, ty)
                if ok:
                    col = (118, 232, 140) if afford else (255, 196, 90)
                else:
                    col = (255, 108, 116)
                self._tile_highlight(tx, ty, None, col + (240,))

        # --------------------------------------------------- mining progress
        if playing and self.player.mining and self.mine_target is not None:
            node = self.mine_target
            sx, sy = self.to_screen(node["x"] + 0.5, node["y"] + 0.5)
            self._hp_bar(screen, sx, sy - 60, 44, self.mine_cycle / MINE_HIT_TIME, UI_AMBER)

        # ---------------------------------------------------------- particles
        for p in self.particles:
            k = max(0.0, p.life / p.max_life)
            r = max(1, int(round(p.size * (0.35 + 0.65 * k))))
            pygame.draw.circle(screen, p.color, (round(p.ix + camx), round(p.iy + camy)), r)

        # ----------------------------------------------------- lightning & laser beams
        for arc in self.arcs:
            if len(arc.points) < 2:
                continue
            pts = []
            for i in range(len(arc.points)):
                wx, wy = arc.points[i]
                sx, sy = self.to_screen(wx, wy)
                pts.append((round(sx), round(sy - 24)))
            # outer cyan glow + inner white core
            pygame.draw.lines(screen, arc.color, False, pts, 5)
            pygame.draw.lines(screen, (240, 252, 255), False, pts, 2)
        for t in self.towers:
            if t.kind == "laser" and t.alive and t.laser_target is not None and t.laser_target.alive:
                sx1, sy1 = self.to_screen(t.x + 0.5, t.y + 0.5)
                sx2, sy2 = self.to_screen(t.laser_target.x, t.laser_target.y)
                w = max(2, int(round(2 + t.laser_ramp * 2)))
                pygame.draw.line(screen, (255, 92, 178), (round(sx1), round(sy1 - 32)), (round(sx2), round(sy2 - 18)), w + 2)
                pygame.draw.line(screen, (255, 240, 250), (round(sx1), round(sy1 - 32)), (round(sx2), round(sy2 - 18)), max(1, w - 1))

        # ------------------------------------------------------ floating text
        for f in self.floats:
            alpha = int(255 * min(1.0, f.life / 0.3))
            if alpha <= 0:
                continue
            draw_text(screen, f.text, (f.ix + camx, f.iy + camy), f.size, f.color,
                      anchor="center", bold=f.bold, shadow=(12, 16, 28), alpha=alpha)

        # ------------------------------------------------------ apply zoom
        if use_zoom:
            zw = max(1, int(round(WIDTH * self.zoom)))
            zh = max(1, int(round(HEIGHT * self.zoom)))
            scaled = pygame.transform.smoothscale(self.world_surf, (zw, zh))
            self.screen.fill(OCEAN_DEEP)
            self.screen.blit(scaled, (round((WIDTH - zw) / 2.0), round((HEIGHT - zh) / 2.0)))
        self._draw_target = self.screen

        # --------------------------------------------------------------- HUD
        self.hud.draw()
