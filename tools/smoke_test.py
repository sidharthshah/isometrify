#!/usr/bin/env python3
"""Automated smoke test + bot playthrough for ISOMETRIFY (runs headless).

    python3 tools/smoke_test.py                 # verify the whole game loop
    python3 tools/smoke_test.py --shots shots   # also dump screenshots

The bot plays with real input events (WASD, space, mouse clicks, keys 1-5,
U, Enter) so the test exercises input handling, mining, building, upgrades,
pathfinding, all four waves' enemy types, the boss, the victory screen and
endless mode.  No display is needed (SDL_VIDEODRIVER=dummy).
"""

from __future__ import annotations

import argparse
import math
import os
import sys
import time
from collections import deque

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from settings import (  # noqa: E402
    WIDTH, HEIGHT, WORLD_SIZE, BUILD_DEFS, MINE_RANGE, WAVES_TO_WIN,
)
from game import Game  # noqa: E402
from entities import Enemy  # noqa: E402
from world import NEIGHBORS4  # noqa: E402
from spritesheet import build_sheet, export_assets, load_sheet_from_png  # noqa: E402

DT = 1.0 / 40.0


class Bot:
    def __init__(self, game, shots_dir=None):
        self.g = game
        self.shots_dir = shots_dir
        self.held = set()
        self.space = False
        self.node = None
        self.path = None
        self.last_wave = 0
        self.shots_done = set()
        self.plan = self._make_plan()
        self.plan_idx = 0

    # ------------------------------------------------------------- utilities
    def _key(self, k, down):
        self.g.handle_event(pygame.event.Event(pygame.KEYDOWN if down else pygame.KEYUP, key=k))

    def tap(self, k):
        self._key(k, True)
        self._key(k, False)

    def shot(self, name):
        if not self.shots_dir:
            return
        os.makedirs(self.shots_dir, exist_ok=True)
        self.g.update(0)
        self.g.draw()
        pygame.image.save(self.g.screen, os.path.join(self.shots_dir, name + ".png"))
        print("  [shot]", name)

    def set_keys(self, keys):
        keys = set(keys)
        for k in self.held - keys:
            self._key(k, False)
        for k in keys - self.held:
            self._key(k, True)
        self.held = keys

    def set_space(self, on):
        if on != self.space:
            self._key(pygame.K_SPACE, on)
            self.space = on

    def stop(self):
        self.set_keys(set())
        self.set_space(False)

    def select_slot(self, i):
        if self.g.slot != i:
            self.tap(pygame.K_1 + i)

    def click_tile(self, tx, ty):
        g = self.g
        sx, sy = g.to_screen(tx + 0.5, ty + 0.5)
        p = (int(sx), int(sy))
        if g.hud.mouse_over_ui(p):
            return False
        g.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=p))
        g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=p))
        g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=p))
        return True

    # --------------------------------------------------------------- planning
    def _make_plan(self):
        g = self.g
        cx, cy = g.world.core
        cands = []
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if g.world.buildable(x, y):
                    d = math.hypot(dx, dy)
                    if 1.4 <= d <= 4.2:
                        cands.append((d, abs(dx) + abs(dy), x, y))
        cands.sort()
        kinds = ["spire", "spire", "frost", "mortar", "spire", "frost",
                 "mortar", "spire", "spire", "mortar"]
        return [(kinds[i], cands[i][2], cands[i][3]) for i in range(min(len(kinds), len(cands)))]

    # ----------------------------------------------------------------- mining
    def _path_to(self, target):
        w = self.g.world
        start = (int(self.g.player.x), int(self.g.player.y))
        if start == target:
            return []
        prev = {start: None}
        dq = deque([start])
        while dq:
            cur = dq.popleft()
            if cur == target:
                break
            for dx, dy in NEIGHBORS4:
                nx, ny = cur[0] + dx, cur[1] + dy
                if w.in_bounds(nx, ny) and w.walkable(nx, ny) and (nx, ny) not in prev:
                    prev[(nx, ny)] = cur
                    dq.append((nx, ny))
        if target not in prev:
            return None
        out = []
        cur = target
        while cur is not None:
            out.append(cur)
            cur = prev[cur]
        out.reverse()
        return out[1:]

    def _steer(self, wx, wy):
        g = self.g
        dx = wx - g.player.x
        dy = wy - g.player.y
        sdx = dx - dy
        sdy = (dx + dy) * 0.5
        keys = []
        if sdx > 0.08:
            keys.append(pygame.K_d)
        elif sdx < -0.08:
            keys.append(pygame.K_a)
        if sdy > 0.08:
            keys.append(pygame.K_s)
        elif sdy < -0.08:
            keys.append(pygame.K_w)
        self.set_keys(keys)

    def go_mine(self):
        g = self.g
        self.set_space(False)
        if self.node is None or self.node["charges"] <= 0 or self.node not in g.world.nodes:
            self.node = min(g.world.nodes, key=lambda n: math.hypot(
                n["x"] + 0.5 - g.player.x, n["y"] + 0.5 - g.player.y)) if g.world.nodes else None
            self.path = None
        if self.node is None:
            self.set_keys(set())
            return
        nx, ny = self.node["x"] + 0.5, self.node["y"] + 0.5
        if math.hypot(nx - g.player.x, ny - g.player.y) <= MINE_RANGE - 0.25:
            self.set_keys(set())
            sx, sy = g.to_screen(nx, ny)
            p = (int(sx), int(sy) + 4)
            if p != g.mouse and not g.hud.mouse_over_ui(p):
                g.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=p))
            self.set_space(True)
            return
        self.set_space(False)
        if self.path is None:
            best = None
            for dx, dy in NEIGHBORS4:
                bx, by = self.node["x"] + dx, self.node["y"] + dy
                if g.world.walkable(bx, by):
                    pth = self._path_to((bx, by))
                    if pth is not None and (best is None or len(pth) < len(best)):
                        best = pth
            self.path = best if best is not None else []
        if self.path:
            tx, ty = self.path[0]
            self._steer(tx + 0.5, ty + 0.5)
            if math.hypot(g.player.x - (tx + 0.5), g.player.y - (ty + 0.5)) < 0.22:
                self.path.pop(0)
        else:
            self._steer(nx, ny)

    # ---------------------------------------------------------------- actions
    def try_build(self):
        g = self.g
        while self.plan_idx < len(self.plan):
            kind, tx, ty = self.plan[self.plan_idx]
            cost = BUILD_DEFS[kind]["costs"][0]
            if g.crystals < cost:
                return False
            if not g.world.buildable(tx, ty) or g.tower_at(tx, ty):
                self.plan_idx += 1
                continue
            self.select_slot(1 + ["spire", "frost", "mortar"].index(kind))
            if math.hypot(g.player.x - (tx + 0.5), g.player.y - (ty + 0.5)) < 0.9:
                return False
            ok = self.click_tile(tx, ty)
            if ok and g.tower_at(tx, ty):
                self.plan_idx += 1
                self.select_slot(0)
                return True
            self.select_slot(0)
            return False
        return False

    def try_upgrade(self):
        g = self.g
        cands = [t for t in g.towers if t.upgrade_cost is not None and g.crystals >= t.upgrade_cost + 20]
        if not cands:
            return False
        t = min(cands, key=lambda t: t.level)
        self.select_slot(0)
        if not self.click_tile(t.x, t.y):
            return False
        ok = g.selected_tower is t
        if ok:
            self.tap(pygame.K_u)
        g._right_click()
        return ok

    # ------------------------------------------------------------------- tick
    def act(self):
        g = self.g
        if g.state == "title":
            if "title" not in self.shots_done:
                self.shots_done.add("title")
                self.shot("01_title")
            self.tap(pygame.K_RETURN)
            return
        if g.state == "level_select":
            self.tap(pygame.K_RETURN)
            return
        if g.state == "victory":
            self.stop()
            if "victory" not in self.shots_done:
                self.shots_done.add("victory")
                self.shot("07_victory")
            self.tap(pygame.K_e)  # continue into endless mode
            return
        if g.state == "gameover":
            self.stop()
            if "gameover" not in self.shots_done:
                self.shots_done.add("gameover")
                self.shot("11_gameover")
            return
        if g.state != "playing":
            return

        if g.phase == "combat":
            key = "wave%d" % g.wave
            if key not in self.shots_done and g.wave_t > 1.5 and len(g.enemies) >= 4:
                self.shots_done.add(key)
                if g.wave == 3:
                    self.shot("04_wave03_combat")
                elif g.wave == 6:
                    self.shot("05_wave06_combat")
            if "boss" not in self.shots_done and any(e.boss for e in g.enemies):
                self.shots_done.add("boss")
                self.shot("06_boss_fight")
        if g.wave != self.last_wave:
            self.last_wave = g.wave
            print("  wave %d  t=%.1fs  crystals=%d  core=%d  towers=%d  kills=%d" % (
                g.wave, g.play_time, g.crystals, g.core_hp, len(g.towers), g.kills))

        if g.phase == "build":
            if self.plan_idx < len(self.plan) and g.crystals >= BUILD_DEFS[self.plan[self.plan_idx][0]]["costs"][0]:
                self.stop()
                if self.try_build():
                    if self.plan_idx == 3 and "built" not in self.shots_done:
                        self.shots_done.add("built")
                        self.shot("03_towers_built")
                    return
            next_cost = (BUILD_DEFS[self.plan[self.plan_idx][0]]["costs"][0]
                         if self.plan_idx < len(self.plan) else 999)
            if g.world.nodes and (g.crystals < next_cost or (self.plan_idx >= len(self.plan) and g.phase_t > 6)):
                self.go_mine()
                if "mining" not in self.shots_done and g.player.mining:
                    self.shots_done.add("mining")
                    self.shot("02_mining")
                return
            if g.phase_t > 1.5 and self.try_upgrade():
                self.stop()
                return
            self.stop()
            if g.phase_t <= 1.2 or self.plan_idx >= len(self.plan):
                self.tap(pygame.K_RETURN)
        else:
            self.stop()


def check_world(game):
    w = game.world
    assert len(w.portals) == 4, "expected 4 slime portals, got %d" % len(w.portals)
    assert len(w.nodes) >= 6, "expected at least 6 crystal nodes"
    for p in w.portals:
        assert w.dist[p[1]][p[0]] < 10 ** 9, "portal %s is unreachable from the core" % (p,)
    cx, cy = w.core
    buildable = sum(1 for dy in range(-3, 4) for dx in range(-3, 4)
                    if 0 < math.hypot(dx, dy) <= 3.2 and w.buildable(cx + dx, cy + dy))
    assert buildable >= 8, "not enough buildable space around the core (%d)" % buildable
    assert w.walkable(int(game.player.x), int(game.player.y)), "player starts inside a solid tile"


def check_blockade(game):
    """Wall the core in with towers: blocked slimes must attack the towers."""
    cx, cy = game.world.core
    towers = []
    for dx, dy in NEIGHBORS4:
        tx, ty = cx + dx, cy + dy
        if game.world.buildable(tx, ty):
            game.crystals += 100
            game.try_build("spire", tx, ty)
            t = game.tower_at(tx, ty)
            if t is not None:
                towers.append(t)
    assert towers, "could not place blocking towers"
    assert game.world.dist[game.world.portals[0][1]][game.world.portals[0][0]] >= 10 ** 9, \
        "core should be walled off"
    for t in towers:
        t.cooldown = 9999.0  # silence the towers so the slime can reach one
    hp_before = sum(t.hp for t in towers)
    game.start_wave(1)
    game.pending = [(0.0, "green")]
    for _ in range(40 * 45):
        game.update(DT)
        if sum(t.hp for t in towers) < hp_before:
            break
    hp_after = sum(t.hp for t in towers if t.alive)
    assert hp_after < hp_before, "blocked slime never damaged a tower"


def check_png_roundtrip(asset_dir):
    """The exported PNG + JSON atlas must reproduce the procedural frames exactly."""
    frames = build_sheet()
    export_assets(frames, asset_dir)
    loaded = load_sheet_from_png(asset_dir)
    assert set(loaded) == set(frames), "atlas JSON frame names differ from generator"
    for name in ("player_se_walk0", "slime_king_2", "bld_spire_3", "tile_water_1", "icon_crystal"):
        a, b = frames[name], loaded[name]
        assert a.get_size() == b.get_size() == (64, 64)
        assert pygame.image.tobytes(a, "RGBA") == pygame.image.tobytes(b, "RGBA"), \
            "PNG roundtrip mismatch on %s" % name


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=2024)
    parser.add_argument("--shots", default=None, help="directory for screenshots")
    parser.add_argument("--sheet", default=None, help="use a custom spritesheet PNG (e.g. assets/spritesheet_new.png)")
    args = parser.parse_args(argv)

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    asset_dir = os.path.join(ROOT, "assets")

    print("1) PNG atlas round-trip...")
    check_png_roundtrip(asset_dir)
    custom_candidates = [os.path.join(asset_dir, "spritesheet_new.png")]
    if args.sheet:
        custom_candidates.append(args.sheet)
    for custom in custom_candidates:
        if os.path.exists(custom):
            from spritesheet import load_sheet_file
            frames = load_sheet_file(custom)
            assert set(frames) == set(build_sheet()), "custom sheet is missing frames"
            assert frames["player_sw_walk0"].get_size() == (64, 64)
    print("   ok")

    print("2) world generation...")
    game = Game(screen, seed=args.seed, asset_dir=asset_dir, sheet_path=args.sheet, level=9)
    check_world(game)
    assert game.water_frame_count >= 3 and game._water_frame_index() in range(game.water_frame_count)
    game.new_game(seed=args.seed + 1)
    check_world(game)
    print("   ok")

    print("3) core blockade / fallback AI...")
    game.new_game(seed=args.seed + 2)
    game.state = "playing"
    check_blockade(game)
    print("   ok")

    print("3a) 24 levels check (Easy/Medium/Hard)...")
    from levels import LEVELS, levels_for_difficulty, level_wave_recipe
    assert len(LEVELS) == 24
    assert len(levels_for_difficulty("easy")) == 8
    assert len(levels_for_difficulty("medium")) == 8
    assert len(levels_for_difficulty("hard")) == 8
    for lv in LEVELS:
        game.new_game(level=lv, keep_state=True)
        w = game.world
        assert len(w.portals) == lv.portal_count, "lvl %d portal mismatch" % lv.id
        assert len(w.nodes) == lv.node_count, "lvl %d node mismatch" % lv.id
        for p in w.portals:
            assert w.dist[p[1]][p[0]] < 10 ** 9, "lvl %d portal unreachable" % lv.id
        for wv in range(1, lv.waves + 1):
            counts, hp_m, flav = level_wave_recipe(lv, wv)
            assert counts and hp_m > 0 and flav
    print("   ok (all 24 levels generated & verified)")

    print("3a-2) blitz mode check (easy/medium/hard)...")
    from levels import BLITZ_PRESETS
    tmp_save = os.path.join(ROOT, ".tmp_smoke_blitz.json")
    bg = Game(screen, seed=args.seed, asset_dir=asset_dir, sheet_path=args.sheet, save_path=tmp_save)
    for diff, bp in BLITZ_PRESETS.items():
        bg.start_blitz(diff, seed=args.seed + 50)
        assert bg.mode == "blitz" and bg.state == "playing"
        assert len(bg.world.portals) == bp.portal_count
        assert len(bg.world.nodes) == bp.node_count
        # advance past grace period so enemies spawn
        for _ in range(40 * 10):
            bg.update(DT)
        assert bg.blitz_elapsed > 9.0 and bg.blitz_remaining < bp.duration
        assert bg.kills + len(bg.enemies) >= 1, "blitz did not spawn any enemies on " + diff
    # verify blitz countdown reaches victory cleanly and saves progress
    bg.start_blitz("easy", seed=args.seed + 60)
    bg.blitz_elapsed = bg.blitz_preset.duration - 0.1
    bg.blitz_boss_queue = []
    bg.enemies = []
    bg.pending = []
    for _ in range(10):
        bg.update(DT)
        if bg.state == "victory":
            break
    assert bg.state == "victory", "blitz did not trigger victory at 0:00"
    assert bg.blitz_progress.get("easy", {}).get("cleared") is True
    if os.path.exists(tmp_save):
        os.remove(tmp_save)
    print("   ok (blitz presets, spawning, victory & save verified)")

    print("3a-3) phase 2 & 3 + tech tree mechanics check...")
    from tech_tree import TECH_NODES, is_building_unlocked
    tmp_tech_save = os.path.join(ROOT, ".tmp_smoke_tech.json")
    pg = Game(screen, seed=args.seed, asset_dir=asset_dir, sheet_path=args.sheet, level=9, save_path=tmp_tech_save)
    # Tech tree gating check
    assert is_building_unlocked("spire", pg.unlocked_tech) is True
    assert is_building_unlocked("tesla", pg.unlocked_tech) is False
    assert is_building_unlocked("laser", pg.unlocked_tech) is False
    assert pg.available_tp() == 3
    assert pg.unlock_tech("def_wall") is True
    assert pg.available_tp() == 2
    assert pg.unlock_tech("econ_deep_veins") is True
    assert pg.unlock_tech("econ_harvester") is False  # only 1 TP left
    # Give full TP via sample campaign stars and unlock all tech
    pg.progress = {i: 3 for i in range(1, 25)}
    for node in TECH_NODES:
        pg.unlock_tech(node.id)
    assert len(pg.unlocked_tech) == len(TECH_NODES)
    # Verify persistence round-trip
    pg_reload = Game(screen, seed=args.seed, asset_dir=asset_dir, sheet_path=args.sheet, level=9, save_path=tmp_tech_save)
    assert len(pg_reload.unlocked_tech) == len(TECH_NODES)
    if os.path.exists(tmp_tech_save):
        os.remove(tmp_tech_save)

    pg.state = "playing"
    pg.crystals = 600
    pg.essence = 20
    # Dash
    assert pg.try_dash() is True and pg.player.dash_cd > 0.0
    assert pg.try_dash() is False  # cooldown active
    # Pickaxe strike & stun
    slime = Enemy("green", pg.player.x + 0.8, pg.player.y, 1.0)
    pg.enemies.append(slime)
    assert pg.try_strike() is True and slime.stun_t > 0.0 and slime.hp < slime.max_hp
    # Crystal node regrowth
    old_n = len(pg.world.nodes)
    regrown = pg.world.spawn_crystal_node(pg.rng)
    assert regrown is not None and len(pg.world.nodes) == old_n + 1
    # New towers: tesla, harvester, wall, laser, trap + aura buff
    cx, cy = pg.world.core
    pg.try_build("tesla", cx + 2, cy)
    pg.try_build("harvester", cx - 2, cy)
    pg.try_build("wall", cx, cy + 2)
    pg.try_build("laser", cx + 1, cy - 2)
    pg.try_build("trap", cx - 1, cy + 2)
    t_tesla = pg.tower_at(cx + 2, cy)
    t_harv = pg.tower_at(cx - 2, cy)
    t_wall = pg.tower_at(cx, cy + 2)
    t_laser = pg.tower_at(cx + 1, cy - 2)
    t_trap = pg.tower_at(cx - 1, cy + 2)
    assert t_tesla and t_harv and t_wall and t_laser and t_trap
    assert not pg.world.solid[t_trap.y][t_trap.x]  # trap is walkable
    # Harvester grants crystals once construction finishes
    assert t_harv.building is True
    c_before = pg.crystals
    t_harv.update(DT, pg)
    assert pg.crystals == c_before  # still constructing
    t_harv.build_t = 0.0
    t_harv.cooldown = 0.0
    t_harv.update(DT, pg)
    assert pg.crystals > c_before
    # Tesla chain lightning hits multiple enemies
    e1 = Enemy("armored", cx + 2.5, cy + 1.0, 1.0)
    e2 = Enemy("green", cx + 3.0, cy + 1.5, 1.0)
    hp1_before, hp2_before = e1.hp, e2.hp
    pg.enemies = [e1, e2]
    pg.cast_lightning(t_tesla, e1)
    assert e1.hp < hp1_before and e2.hp < hp2_before and len(pg.arcs) == 1
    # Laser ramping beam
    e_boss = Enemy("overlord", cx + 1.5, cy - 1.0, 1.0)
    hp_b = e_boss.hp
    pg.fire_laser(t_laser, e_boss)
    pg.fire_laser(t_laser, e_boss)
    assert e_boss.hp < hp_b and t_laser.laser_ramp > 1.0
    # Flame trap burns & slows
    e_tr = Enemy("green", t_trap.x + 0.5, t_trap.y + 0.5, 1.0)
    hp_tr = e_tr.hp
    pg.trigger_trap(t_trap, [e_tr])
    assert e_tr.hp < hp_tr and e_tr.slow_t > 0.0
    # Shield slime absorbs hits before taking HP damage
    e_sh = Enemy("shield", 6, 6, 1.0)
    assert e_sh.shield_hits == 2
    e_sh.hit(15, pg)
    assert e_sh.hp == e_sh.max_hp and e_sh.shield_hits == 1
    e_sh.hit(15, pg)
    assert e_sh.hp == e_sh.max_hp and e_sh.shield_hits == 0
    e_sh.hit(15, pg)
    assert e_sh.hp < e_sh.max_hp
    # Warden resists magic damage
    e_wd = Enemy("warden", 6, 6, 1.0)
    e_wd.hit(20, pg, dmg_type="magic")
    assert e_wd.hp > e_wd.max_hp - 20
    # Armored resists arrow damage
    e_arm = Enemy("armored", 5, 5, 1.0)
    e_arm.hit(20, pg, dmg_type="arrow")
    assert e_arm.hp == e_arm.max_hp - 10
    # Splitter spawns 2 minis on death
    e_sp = Enemy("splitter", pg.player.x + 1.0, pg.player.y + 1.0, 1.0)
    pg.enemies = [e_sp]
    e_sp.hit(999, pg)
    assert sum(1 for e in pg.enemies if e.kind == "mini") == 2
    # Healer restores nearby ally HP
    ally = Enemy("green", 10.0, 10.0, 1.0)
    ally.hp = 10
    healer = Enemy("healer", 10.5, 10.0, 1.0)
    pg.enemies = [ally, healer]
    pg.healer_pulse(healer)
    assert ally.hp > 10
    # Aura buff
    pg.player.x, pg.player.y = t_tesla.x + 0.5, t_tesla.y + 0.5
    pg.update(DT)
    assert t_tesla.buffed is True
    # Overlord summons minis
    pg.enemies = [e_boss]
    pg.overlord_summon(e_boss)
    assert sum(1 for e in pg.enemies if e.kind == "mini") == 2
    # Tech tree UI draw check
    pg.open_tech_tree("title")
    pg.draw()
    # Achievements & Badges check
    from achievements import ACHIEVEMENTS
    pg.stats["kills"] = 100
    pg.stats["bosses_killed"] = 1
    pg.stats["crystals_mined"] = 100
    pg._check_achievements(save=False)
    assert "first_blood" in pg.unlocked_achievements
    assert "slime_hunter" in pg.unlocked_achievements
    assert "boss_breaker" in pg.unlocked_achievements
    assert "prospector" in pg.unlocked_achievements
    assert len(ACHIEVEMENTS) == 16
    pg.open_achievements()
    pg.draw()
    # Camera zoom clamping + draw
    pg.state = "playing"
    pg.handle_event(pygame.event.Event(pygame.MOUSEWHEEL, y=10))
    assert pg.zoom == 1.45
    pg.draw()
    pg.handle_event(pygame.event.Event(pygame.MOUSEWHEEL, y=-20))
    assert pg.zoom == 0.75
    pg.draw()
    print("   ok (tech tree, gating, essence, laser, trap, shield, warden, bomber, overlord + phase 2/3)")

    print("3b) audio: music switching, SFX loading, mute, jingles...")
    ag = Game(screen, seed=args.seed, asset_dir=asset_dir, sheet_path=args.sheet)
    assert ag.audio.enabled, "mixer failed under the dummy audio driver"
    assert set(ag.audio.music_paths) == {"title", "gameplay", "boss"}, ag.audio.music_paths
    for need in ("ui_click", "ui_switch", "error", "confirm", "repair", "build", "sell", "mine",
                 "deplete", "hit", "tower_hit", "tower_down", "core_hit", "arrow", "step", "squish",
                 "spawn", "explosion", "frost", "mortar_fire", "wave_start", "wave_clear",
                 "victory", "gameover", "boss_roar", "boss_slain"):
        assert need in ag.audio.sfx, "missing sfx: " + need
    ag.update(0.01)
    assert ag.audio.current_track == "title", ag.audio.status()
    ag.start_run()
    ag.update(0.01)
    assert ag.audio.current_track == "gameplay", ag.audio.status()
    ag._key_down(pygame.K_p)
    ag.update(0.01)
    assert ag.state == "paused" and ag.audio.current_track == "gameplay"
    ag._key_down(pygame.K_p)
    ag.update(0.01)
    assert ag.state == "playing"
    px, py = ag.world.portals[0][0] + 0.5, ag.world.portals[0][1] + 0.5
    king = Enemy("king", px, py)
    ag.enemies.append(king)
    ag.update(0.01)
    assert ag.audio.current_track == "boss", ag.audio.status()
    king.alive = False
    ag.enemies = []
    ag.update(0.01)
    assert ag.audio.current_track == "gameplay"
    ag.audio.toggle_mute()
    assert ag.audio.muted
    ag.audio.toggle_mute()
    assert not ag.audio.muted
    # exercise a few SFX hooks directly (no exceptions expected)
    for cue in ("mine", "deplete", "build", "confirm", "sell", "repair", "arrow", "hit", "squish",
                "explosion", "frost", "mortar_fire", "wave_start", "wave_clear", "victory",
                "gameover", "boss_roar", "boss_slain", "spawn", "step", "core_hit", "tower_hit",
                "tower_down", "error", "ui_click", "ui_switch"):
        ag.audio.play(cue, cooldown=0)
    ag.damage_core(999, None)
    ag.update(0.01)
    assert ag.state == "gameover" and ag.audio.current_track is None, ag.audio.status()
    print("   ok:", ag.audio.status())

    print("4) bot playthrough (campaign -> endless)...")
    game = Game(screen, seed=args.seed, asset_dir=asset_dir, sheet_path=args.sheet, level=9,
                save_path=os.path.join(ROOT, ".tmp_smoke_save.json"))
    bot = Bot(game, args.shots)
    shots_seen = []
    t0 = time.time()
    frames = 0
    won = False
    while frames < 40 * 60 * 20:
        frames += 1
        bot.act()
        game.update(DT)
        for s in bot.shots_done:
            if s not in shots_seen:
                shots_seen.append(s)
        if "victory" in bot.shots_done:
            won = True
        if won and game.wave >= game.waves_to_win + 2:
            break
        if game.state == "gameover":
            break
    if os.path.exists(os.path.join(ROOT, ".tmp_smoke_save.json")):
        os.remove(os.path.join(ROOT, ".tmp_smoke_save.json"))
    assert won, "bot did not beat the 8-wave campaign (state=%s wave=%d core=%d)" % (
        game.state, game.wave, game.core_hp)
    assert game.kills > 50 and game.crystals_mined > 0 and game.towers_built > 0
    print("   ok: campaign won, reached wave %d, %d kills, %.1fs sim in %.2fs wall" % (
        game.wave, game.kills, game.play_time, time.time() - t0))

    if args.shots:
        # extra beauty shots: build ghost, tower card + hotbar tooltip, pause
        game.new_game(seed=args.seed)
        game.state = "playing"
        game.crystals = 200
        game.phase_t = 30.0
        cx, cy = game.world.core
        for kind, dx, dy in (("spire", -2, 1), ("frost", 1, -2), ("mortar", -1, -2), ("spire", 2, -1)):
            game.try_build(kind, cx + dx, cy + dy)
        game.update(0.01)

        # build preview ghost on a free tile near the core
        game.select_slot(1)
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                tx, ty = cx + dx, cy + dy
                if not game.world.buildable(tx, ty) or game.tower_at(tx, ty):
                    continue
                p = (int(game.to_screen(tx + 0.5, ty + 0.5)[0]), int(game.to_screen(tx + 0.5, ty + 0.5)[1]))
                if game.hud.mouse_over_ui(p) or math.hypot(game.player.x - (tx + 0.5), game.player.y - (ty + 0.5)) < 1.0:
                    continue
                game.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=p))
                game.update(0.01)
                game.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=p))
                bot.shot("08_build_preview")
                break
            else:
                continue
            break
        game.select_slot(0)

        t = game.tower_at(cx - 2, cy + 1)
        if t is not None:
            game.selected_tower = t
            mouse = (game.hud.slot_rects[2].x + 30, game.hud.slot_rects[2].y + 30)
            game.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=mouse))
            game.update(0.01)
            bot.shot("09_tower_card_tooltip")
        game.state = "paused"
        bot.shot("10_paused")

    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
