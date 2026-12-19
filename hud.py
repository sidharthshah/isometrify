"""HUD + overlay screens for ISOMETRIFY.

The HUD is deliberately built out of small, labelled pieces so the layout can
be studied / swapped:

    top-left      camp core health (flame icon, bar, numbers)
    top-centre    wave tracker (phase, countdown / progress, boss bar)
    top-right     crystal wallet + island minimap + toast notifications
    bottom-centre hotbar (5 slots: pickaxe, 3 towers, repair) with cost chips
    bottom-left   context card: controls, or selected tower stats + buttons
    tooltips      hotbar hover, crystal-node hover, tower hover
    overlays      title, pause, victory, game over

Everything is drawn on one reusable SRCALPHA overlay that is blitted once per
frame, so translucent panels blend correctly over the world.
"""

from __future__ import annotations

import math

import pygame

import settings as S
from settings import (
    WIDTH, HEIGHT, SLOTS, BUILD_DEFS, WORLD_SIZE, WATER, SAND, GRASS, MOSS, PATH,
    COBBLE, STONE, WASTE, HALF_W, HALF_H, MINE_RANGE, EARLY_CALL_BONUS, DASH_COOLDOWN,
    ENEMY_DEFS, SLIME_COLORS,
)
from levels import (
    LEVELS, DIFFICULTIES, DIFFICULTY_META, levels_for_difficulty,
    MODE_CAMPAIGN, MODE_BLITZ, BLITZ_PRESETS, level_wave_recipe,
)
from tech_tree import (
    BRANCHES, BRANCH_META, TECH_NODES, TECH_BY_ID,
    nodes_for_branch, total_tp_earned, spent_tp, can_unlock as can_unlock_tech,
    is_building_unlocked,
)
from ui import (
    draw_text, text_width, render_text, panel, bar, draw_sprite, skin_panel, button_skin,
    slot_skin, mult_sprite,
)
from settings import (
    UI_PANEL, UI_BORDER, UI_BORDER_HI, UI_TEXT, UI_MUTED, UI_AMBER,
    UI_CYAN, UI_GREEN, UI_RED, UI_GOLD, UI_ESSENCE,
)

PAD = 16

MINIMAP_COLORS = {
    WATER: (52, 122, 190),
    SAND: (232, 208, 152),
    GRASS: (104, 184, 90),
    MOSS: (80, 156, 98),
    PATH: (206, 170, 114),
    COBBLE: (176, 168, 152),
    STONE: (156, 170, 186),
    WASTE: (136, 102, 204),
}

def _fmt_secs(t):
    return "%d" % max(0, int(math.ceil(t)))


def _fmt_clock(t):
    secs = max(0, int(math.ceil(t)))
    m, s = divmod(secs, 60)
    return "%02d:%02d" % (m, s)


class HUD:
    def __init__(self, game):
        self.game = game
        self.overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.notices = []
        self.banner = None
        self.crystal_pulse = 0.0
        self.insufficient_flash = 0.0
        self.time = 0.0

        # ---- fixed layout ------------------------------------------------
        self.core_panel = pygame.Rect(PAD, PAD, 304, 78)
        self.wave_panel = pygame.Rect(WIDTH // 2 - 196, PAD, 392, 78)
        self.boss_panel = pygame.Rect(WIDTH // 2 - 196, PAD + 86, 392, 30)
        self.crystal_panel = pygame.Rect(WIDTH - PAD - 210, PAD, 210, 62)
        self.minimap_panel = pygame.Rect(WIDTH - PAD - 188, PAD + 62 + 8, 188, 214)
        self.map_rect = pygame.Rect(self.minimap_panel.x + 10, self.minimap_panel.y + 34, 168, 168)
        self.map_cell = self.map_rect.w / float(WORLD_SIZE)

        self.slot_size = 50
        self.slot_gap = 4
        n_slots = len(SLOTS)
        hb_w = n_slots * self.slot_size + (n_slots - 1) * self.slot_gap + 20
        self.hotbar_panel = pygame.Rect(WIDTH // 2 - hb_w // 2, HEIGHT - PAD - 74, hb_w, 74)
        self.slot_rects = []
        for i in range(n_slots):
            x = self.hotbar_panel.x + 10 + i * (self.slot_size + self.slot_gap)
            y = self.hotbar_panel.y + 12
            self.slot_rects.append(pygame.Rect(x, y, self.slot_size, self.slot_size))

        self.ctx_panel = pygame.Rect(PAD, HEIGHT - PAD - 164, 328, 164)
        self.btn_upgrade = pygame.Rect(self.ctx_panel.x + 10, self.ctx_panel.bottom - 48, 148, 36)
        self.btn_sell = pygame.Rect(self.ctx_panel.right - 10 - 148, self.ctx_panel.bottom - 48, 148, 36)

        # ---- level select layout -----------------------------------------
        tab_w, tab_h, tab_gap = 244, 48, 18
        tx0 = WIDTH // 2 - (3 * tab_w + 2 * tab_gap) // 2
        self.ls_tab_rects = {}
        for i, diff in enumerate(DIFFICULTIES):
            self.ls_tab_rects[diff] = pygame.Rect(tx0 + i * (tab_w + tab_gap), 138, tab_w, tab_h)

        card_w, card_h, cgap_x, cgap_y = 256, 162, 16, 16
        grid_w = 4 * card_w + 3 * cgap_x
        gx0 = WIDTH // 2 - grid_w // 2
        gy0 = 208
        self.ls_card_rects = []
        for idx in range(8):
            col = idx % 4
            row = idx // 4
            self.ls_card_rects.append(pygame.Rect(
                gx0 + col * (card_w + cgap_x),
                gy0 + row * (card_h + cgap_y),
                card_w, card_h,
            ))
        self.ls_detail_rect = pygame.Rect(gx0, 574, grid_w, 126)
        self.ls_play_btn = pygame.Rect(self.ls_detail_rect.right - 24 - 210, self.ls_detail_rect.centery - 24, 210, 48)
        self.ls_back_btn = pygame.Rect(self.ls_play_btn.x - 14 - 120, self.ls_detail_rect.centery - 24, 120, 48)

        # ---- title mode buttons ------------------------------------------
        tbw, tbh, tbgap = 224, 58, 20
        tbx0 = WIDTH // 2 - (3 * tbw + 2 * tbgap) // 2
        self.title_btn_campaign = pygame.Rect(tbx0, 658, tbw, tbh)
        self.title_btn_blitz = pygame.Rect(tbx0 + tbw + tbgap, 658, tbw, tbh)
        self.title_btn_tech = pygame.Rect(tbx0 + 2 * (tbw + tbgap), 658, tbw, tbh)

        # ---- tech tree layout --------------------------------------------
        nw, nh, ngap_x, ngap_y = 248, 86, 20, 18
        tw_all = 4 * nw + 3 * ngap_x
        tx0 = WIDTH // 2 - tw_all // 2
        ty0 = 186
        self.tech_col_x = [tx0 + bi * (nw + ngap_x) for bi in range(4)]
        self.tech_node_rects = {}
        for bi in range(4):
            for ti in range(4):
                self.tech_node_rects[(bi, ti)] = pygame.Rect(
                    tx0 + bi * (nw + ngap_x),
                    ty0 + ti * (nh + ngap_y),
                    nw, nh,
                )
        self.tech_detail_rect = pygame.Rect(tx0, 608, tw_all, 108)
        self.tech_unlock_btn = pygame.Rect(self.tech_detail_rect.right - 22 - 200, self.tech_detail_rect.centery - 24, 200, 48)
        self.tech_back_btn = pygame.Rect(self.tech_unlock_btn.x - 14 - 120, self.tech_detail_rect.centery - 24, 120, 48)

        # ---- blitz select layout -----------------------------------------
        bzw, bzh, bzgap = 320, 290, 28
        bzx0 = WIDTH // 2 - (3 * bzw + 2 * bzgap) // 2
        self.bz_card_rects = {}
        for i, diff in enumerate(DIFFICULTIES):
            self.bz_card_rects[diff] = pygame.Rect(bzx0 + i * (bzw + bzgap), 210, bzw, bzh)
        self.bz_play_btn = pygame.Rect(WIDTH // 2 - 4, 558, 240, 52)
        self.bz_back_btn = pygame.Rect(WIDTH // 2 - 4 - 16 - 140, 558, 140, 52)

        # ---- pause buttons -----------------------------------------------
        pbw, pbh, pbgap = 178, 46, 14
        pbx0 = WIDTH // 2 - (4 * pbw + 3 * pbgap) // 2
        pby = 636
        self.pause_btn_resume = pygame.Rect(pbx0, pby, pbw, pbh)
        self.pause_btn_restart = pygame.Rect(pbx0 + (pbw + pbgap), pby, pbw, pbh)
        self.pause_btn_mode = pygame.Rect(pbx0 + 2 * (pbw + pbgap), pby, pbw, pbh)
        self.pause_btn_menu = pygame.Rect(pbx0 + 3 * (pbw + pbgap), pby, pbw, pbh)

        # ---- victory / gameover buttons ----------------------------------
        bw, bh, bgap = 166, 46, 14
        bx0 = WIDTH // 2 - (4 * bw + 3 * bgap) // 2
        by = 556
        self.end_btn_primary = pygame.Rect(bx0, by, bw, bh)
        self.end_btn_endless = pygame.Rect(bx0 + (bw + bgap), by, bw, bh)
        self.end_btn_levels = pygame.Rect(bx0 + 2 * (bw + bgap), by, bw, bh)
        self.end_btn_retry = pygame.Rect(bx0 + 3 * (bw + bgap), by, bw, bh)

    # -------------------------------------------------------------- state API
    def reset(self):
        self.notices = []
        self.banner = None
        self.crystal_pulse = 0.0
        self.insufficient_flash = 0.0

    def add_notice(self, text, color=UI_TEXT, icon=None, life=3.4):
        self.notices.insert(0, {
            "text": text, "color": color, "icon": icon,
            "life": life, "max_life": life,
        })
        del self.notices[4:]

    def show_banner(self, title, sub="", color=UI_AMBER, life=2.4):
        self.banner = {"title": title, "sub": sub, "color": color, "life": life, "t": 0.0}

    def pulse_crystals(self):
        self.crystal_pulse = 0.28

    def flash_insufficient(self):
        self.insufficient_flash = 0.45

    def update(self, dt):
        self.time += dt
        for n in self.notices:
            n["life"] -= dt
        self.notices = [n for n in self.notices if n["life"] > 0]
        if self.banner is not None:
            self.banner["t"] += dt
            if self.banner["t"] >= self.banner["life"]:
                self.banner = None
        if self.crystal_pulse > 0:
            self.crystal_pulse = max(0.0, self.crystal_pulse - dt)
        if self.insufficient_flash > 0:
            self.insufficient_flash = max(0.0, self.insufficient_flash - dt)

    # ---------------------------------------------------------- layout queries
    def hit_slot(self, pos):
        for i, r in enumerate(self.slot_rects):
            if r.collidepoint(pos):
                return i
        return None

    def mouse_over_ui(self, pos):
        rects = (self.core_panel, self.wave_panel, self.boss_panel, self.crystal_panel,
                 self.minimap_panel, self.hotbar_panel, self.ctx_panel)
        return any(r.collidepoint(pos) for r in rects)

    # =================================================================== draw
    def draw(self):
        ov = self.overlay
        g = self.game
        frames = g.sheet
        # pass 1: the in-game HUD
        if g.state not in ("title", "level_select", "blitz_select", "tech_tree"):
            ov.fill((0, 0, 0, 0))
            self._draw_core(ov, g, frames)
            self._draw_wave(ov, g, frames)
            self._draw_crystals(ov, g, frames)
            self._draw_minimap(ov, g, frames)
            self._draw_notices(ov, frames)
            self._draw_hotbar(ov, g, frames)
            self._draw_context(ov, g, frames)
            if g.state == "playing":
                self._draw_tooltips(ov, g, frames)
                if self.banner is not None:
                    self._draw_banner(ov)
            g.screen.blit(ov, (0, 0))
        # pass 2: dim + overlay screen (keeps the HUD visible underneath on pause / end screens)
        if g.state != "playing":
            ov.fill((0, 0, 0, 0))
            self._draw_state_overlay(ov, g, frames)
            g.screen.blit(ov, (0, 0))

    # ----------------------------------------------------------- top-left core
    def _draw_core(self, ov, g, frames):
        r = self.core_panel
        skin_panel(ov, r, variant="navy", accent=UI_RED if g.core_flash > 0 else None)
        ic = (r.x + 42, r.y + r.height // 2)
        pygame.draw.circle(ov, (255, 180, 80, 34), ic, 28)
        pygame.draw.circle(ov, (255, 192, 84, 130), ic, 28, 2)
        draw_sprite(ov, frames["icon_flame"], ic, size=46)

        frac = g.core_hp / g.core_max if g.core_max else 0.0
        col = UI_GREEN if frac > 0.5 else (UI_AMBER if frac > 0.25 else UI_RED)
        if g.mode == MODE_BLITZ:
            dmeta = DIFFICULTY_META[g.blitz_diff]
            sub_left = "BLITZ · %s" % dmeta["short"]
            sub_right = g.blitz_preset.name
        else:
            lv = g.level_def
            dmeta = DIFFICULTY_META[lv.difficulty]
            sub_left = "LVL %d · %s" % (lv.id, dmeta["short"])
            sub_right = lv.name
        draw_text(ov, "CAMP CORE", (r.x + 82, r.y + 11), 18, UI_MUTED, bold=True)
        draw_text(ov, "%d / %d" % (g.core_hp, g.core_max), (r.right - 16, r.y + 11), 18,
                  UI_RED if g.core_flash > 0 else UI_TEXT, anchor="topright", bold=True)
        bar(ov, pygame.Rect(r.x + 82, r.y + 40, r.w - 98, 14), frac, col, border=(8, 12, 24, 200))
        draw_text(ov, sub_left, (r.x + 82, r.y + 57), 13, dmeta["color"], bold=True)
        draw_text(ov, sub_right, (r.right - 16, r.y + 57), 13, (158, 172, 204), anchor="topright")

    # -------------------------------------------------------- top-centre wave
    def _draw_wave(self, ov, g, frames):
        r = self.wave_panel
        skin_panel(ov, r, variant="navy")
        if g.mode == MODE_BLITZ:
            bp = g.blitz_preset
            frac = min(1.0, max(0.0, g.blitz_elapsed / max(1.0, bp.duration)))
            boss_fight = any(e.boss and e.alive for e in g.enemies)
            col = UI_RED if (boss_fight or g.blitz_remaining < 30.0) else (UI_AMBER if g.blitz_tier >= 2 else UI_GREEN)
            draw_text(ov, _fmt_clock(g.blitz_remaining), (r.x + 18, r.y + 8), 28, col, bold=True)
            draw_text(ov, "TIER %d · %s" % (g.blitz_tier, g.blitz_tier_label),
                      (r.right - 18, r.y + 12), 16, UI_MUTED, anchor="topright", bold=True)
            bar(ov, pygame.Rect(r.x + 18, r.y + 40, r.w - 36, 12), frac, col, border=(8, 12, 24, 190))
            draw_text(ov, "%d active  ·  +%d crystals / %ds" % (
                len(g.enemies), int(bp.crystal_trickle), int(round(bp.trickle_interval))),
                (r.x + 18, r.y + 57), 15, (176, 188, 220))
        elif g.phase == "build":
            title = "GET READY" if g.wave == 0 else "WAVE %d CLEARED" % g.wave
            total = g.first_build_time if g.wave == 0 else g.build_time
            frac = 1.0 - max(0.0, g.phase_t) / max(0.001, total)
            col = UI_AMBER
            draw_text(ov, title, (r.x + 18, r.y + 9), 25, UI_AMBER, bold=True)
            draw_text(ov, "WAVE %d IN %ss" % (g.wave + 1, _fmt_secs(g.phase_t)),
                      (r.right - 18, r.y + 12), 17, UI_MUTED, anchor="topright", bold=True)
            bar(ov, pygame.Rect(r.x + 18, r.y + 40, r.w - 36, 12), frac, col, border=(8, 12, 24, 190))
            draw_text(ov, "ENTER: call wave early  (+%d crystals)" % EARLY_CALL_BONUS,
                      (r.x + 18, r.y + 57), 16, (176, 188, 220))
            # upcoming wave composition preview strip
            if g.state in ("playing", "paused"):
                self._draw_wave_preview(ov, g, frames, r)
        else:
            remaining = len(g.enemies) + len(g.pending)
            total = max(1, g.wave_total)
            frac = 1.0 - remaining / total
            boss_fight = any(e.boss and e.alive for e in g.enemies)
            col = UI_RED if boss_fight else UI_AMBER
            if g.endless or g.wave > g.waves_to_win:
                title = "WAVE %d" % g.wave
            else:
                title = "WAVE %d / %d" % (g.wave, g.waves_to_win)
            draw_text(ov, title, (r.x + 18, r.y + 9), 25, col, bold=True)
            draw_text(ov, "%d LEFT" % remaining, (r.right - 18, r.y + 12), 17, UI_MUTED,
                      anchor="topright", bold=True)
            bar(ov, pygame.Rect(r.x + 18, r.y + 40, r.w - 36, 12), frac, col, border=(8, 12, 24, 190))
            draw_text(ov, "Defend the camp core!", (r.x + 18, r.y + 57), 16, (176, 188, 220))

        # boss health bar
        boss = next((e for e in g.enemies if e.boss and e.alive), None)
        if boss is not None and g.state in ("playing", "paused"):
            br = self.boss_panel
            skin_panel(ov, br, variant="purple", accent=(196, 120, 240), shadow=False)
            draw_text(ov, boss.defn["name"].upper(), (br.x + 12, br.centery - 1), 16, (240, 214, 255),
                      anchor="midleft", bold=True)
            bar(ov, pygame.Rect(br.x + 126, br.y + 8, br.w - 138, 14), boss.hp / boss.max_hp,
                (196, 110, 240), border=(10, 14, 26, 200))

    def _draw_wave_preview(self, ov, g, frames, wave_rect):
        next_wave = g.wave + 1
        counts, _hp_mult, _flav = level_wave_recipe(g.level_def, next_wave)
        order = ("green", "purple", "splitter", "armored", "healer", "shield", "warden", "bomber", "brute", "king", "overlord")
        items = [(k, counts[k]) for k in order if counts.get(k, 0) > 0]
        if not items:
            return
        has_boss = counts.get("king", 0) > 0 or counts.get("overlord", 0) > 0
        label = "NEXT WAVE:"
        label_w = text_width(label, 14, True)
        chip_gap = 8
        chip_ws = []
        for k, cnt in items:
            txt = "×%d" % cnt
            chip_ws.append(26 + text_width(txt, 14, True) + 10)
        total_w = max(210, 16 + label_w + 10 + sum(chip_ws) + chip_gap * (len(items) - 1) + 14)
        pr = pygame.Rect(wave_rect.centerx - total_w // 2, wave_rect.bottom + 6, total_w, 34)
        skin_panel(
            ov, pr,
            variant="purple" if has_boss else "navy",
            accent=(196, 120, 240) if has_boss else None,
            accent_width=2,
            shadow=False,
        )
        draw_text(ov, label, (pr.x + 14, pr.centery - 1), 14,
                  (240, 210, 255) if has_boss else UI_MUTED, anchor="midleft", bold=True)
        cx = pr.x + 14 + label_w + 10
        for (k, cnt), cw in zip(items, chip_ws):
            chip = pygame.Rect(cx, pr.y + 5, cw, 24)
            base_col = SLIME_COLORS.get(k, ((180, 190, 210),))[0]
            pygame.draw.rect(ov, (12, 16, 30, 210), chip, border_radius=7)
            pygame.draw.rect(ov, (*base_col, 140), chip, 1, border_radius=7)
            spr_name = "%s_1" % ENEMY_DEFS[k]["prefix"]
            if spr_name in frames:
                draw_sprite(ov, frames[spr_name], (chip.x + 13, chip.centery), size=20)
            draw_text(ov, "×%d" % cnt, (chip.x + 25, chip.centery - 1), 14,
                      UI_TEXT if k != "king" else UI_GOLD, anchor="midleft", bold=True)
            cx += cw + chip_gap

    # ----------------------------------------------------- top-right crystals
    def _draw_crystals(self, ov, g, frames):
        r = self.crystal_panel
        flash = self.insufficient_flash > 0 and int(self.insufficient_flash * 20) % 2 == 0
        skin_panel(ov, r, variant="navy", accent=UI_RED if flash else None)
        pulse = self.crystal_pulse > 0
        size = 34 if pulse else 30
        draw_sprite(ov, frames["icon_crystal"], (r.x + 24, r.y + r.height // 2), size=size)
        draw_text(ov, "CRYSTALS", (r.x + 44, r.y + 10), 12, UI_MUTED, bold=True)
        num_col = UI_CYAN if pulse else UI_TEXT
        draw_text(ov, str(g.crystals), (r.x + 44, r.y + 24), 24, num_col, bold=True)

        # Essence counter beside crystals
        div_x = r.x + 118
        pygame.draw.line(ov, (68, 84, 128, 160), (div_x, r.y + 12), (div_x, r.bottom - 12), 1)
        if "icon_essence" in frames:
            draw_sprite(ov, frames["icon_essence"], (div_x + 20, r.y + r.height // 2), size=26)
        draw_text(ov, "ESSENCE", (div_x + 36, r.y + 10), 12, UI_MUTED, bold=True)
        draw_text(ov, str(g.essence), (div_x + 36, r.y + 24), 24, UI_ESSENCE, bold=True)

    # ---------------------------------------------------------------- minimap
    def _draw_minimap(self, ov, g, frames):
        r = self.minimap_panel
        skin_panel(ov, r, variant="navy")
        draw_text(ov, "ISLAND MAP", (r.x + 12, r.y + 9), 15, UI_MUTED, bold=True)
        draw_text(ov, "%d x %d" % (WORLD_SIZE, WORLD_SIZE), (r.right - 12, r.y + 11), 13,
                  (104, 118, 154), anchor="topright")
        mr = self.map_rect
        cell = self.map_cell
        n = WORLD_SIZE
        grid = g.world.grid
        for y in range(n):
            row = grid[y]
            py0 = mr.y + int(y * cell)
            py1 = mr.y + int((y + 1) * cell)
            for x in range(n):
                px0 = mr.x + int(x * cell)
                px1 = mr.x + int((x + 1) * cell)
                col = MINIMAP_COLORS.get(row[x], (60, 70, 90))
                ov.fill(col, (px0, py0, px1 - px0, py1 - py0))

        # viewport parallelogram
        tmp = pygame.Surface((mr.w, mr.h), pygame.SRCALPHA)
        cx = g.cam_x
        cy = g.cam_y
        pts = []
        for sx, sy in ((0, 0), (WIDTH, 0), (WIDTH, HEIGHT), (0, HEIGHT)):
            ix = sx - cx
            iy = sy - cy
            gx = (ix / HALF_W + iy / HALF_H) / 2.0
            gy = (iy / HALF_H - ix / HALF_W) / 2.0
            pts.append((gx * cell, gy * cell))
        pygame.draw.polygon(tmp, (255, 255, 255, 30), pts)
        pygame.draw.polygon(tmp, (255, 255, 255, 96), pts, 1)
        ov.blit(tmp, mr.topleft)

        def dot(wx, wy, col, rad, outline=None):
            px = int(mr.x + wx * cell)
            py = int(mr.y + wy * cell)
            if outline is not None:
                pygame.draw.circle(ov, outline, (px, py), rad + 1)
            pygame.draw.circle(ov, col, (px, py), rad)

        # portals
        for px, py in g.world.portals:
            dot(px + 0.5, py + 0.5, (214, 140, 255), 3)
        # crystal nodes
        for node in g.world.nodes:
            dot(node["x"] + 0.5, node["y"] + 0.5, (120, 236, 252), 2)
        # towers
        tcols = {"spire": (255, 198, 96), "frost": (124, 224, 255), "mortar": (255, 128, 84)}
        for t in g.towers:
            dot(t.x + 0.5, t.y + 0.5, tcols.get(t.kind, UI_AMBER), 3, outline=(12, 16, 30))
        # core
        core_col = (255, 108, 112) if g.state == "gameover" else (255, 198, 86)
        cxw, cyw = g.world.core[0] + 0.5, g.world.core[1] + 0.5
        dot(cxw, cyw, core_col, 4, outline=(12, 16, 30))
        # enemies
        for e in g.enemies:
            if e.alive:
                dot(e.x, e.y, (255, 96, 110) if not e.boss else (255, 220, 240),
                    4 if e.boss else 2, outline=None if not e.boss else (140, 40, 90))
        # player
        dot(g.player.x, g.player.y, (255, 255, 255), 3, outline=(20, 24, 40))

        pygame.draw.rect(ov, (10, 14, 28, 220), mr.inflate(6, 6), 2, border_radius=6)

    # -------------------------------------------------------------- notices
    def _draw_notices(self, ov, frames):
        y = self.minimap_panel.bottom + 10
        for n in self.notices:
            life = n["life"]
            alpha = 255 if life > 0.45 else int(255 * max(0.0, life / 0.45))
            age = n["max_life"] - life
            slide = int(max(0.0, 1.0 - age / 0.16) * 26)
            icon = n.get("icon")
            tw = text_width(n["text"], 16)
            w = max(170, min(340, tw + (54 if icon else 40)))
            rect = pygame.Rect(WIDTH - PAD - w + slide, y, w, 34)
            skin_panel(ov, rect, variant="navy", alpha=alpha, shadow=False)
            if icon and icon in frames:
                draw_sprite(ov, frames[icon], (rect.x + 20, rect.centery), size=24, alpha=alpha)
                tx = rect.x + 38
            else:
                pygame.draw.circle(ov, (*n["color"][:3], alpha), (rect.x + 16, rect.centery), 4)
                tx = rect.x + 28
            draw_text(ov, n["text"], (tx, rect.centery - 1), 16, n["color"], anchor="midleft", alpha=alpha)
            y += 40

    # ---------------------------------------------------------------- hotbar
    def _draw_hotbar(self, ov, g, frames):
        r = self.hotbar_panel
        skin_panel(ov, r, variant="navy")
        hovered_idx = self.hit_slot(g.mouse) if g.state == "playing" else None
        for i, sr in enumerate(self.slot_rects):
            sd = SLOTS[i]
            selected = (g.slot == i)
            hovered = (hovered_idx == i)
            rect = sr.move(0, -4) if selected else sr
            locked = (sd["kind"] == "build" and not is_building_unlocked(sd["id"], g.unlocked_tech))
            ess_need = int(sd.get("essence", 0))
            afford = (not locked) and (sd["kind"] == "tool" or (g.crystals >= sd["cost"] and g.essence >= ess_need))
            if selected:
                pygame.draw.rect(ov, (255, 192, 84, 46), rect.inflate(8, 8), border_radius=14)
                state = "selected"
            elif hovered:
                state = "hover"
            elif not afford:
                state = "dim"
            else:
                state = "normal"
            if not slot_skin(ov, rect, state):
                fill = (44, 54, 94, 242) if selected else (25, 30, 54, 228)
                pygame.draw.rect(ov, fill, rect, border_radius=10)
                pygame.draw.rect(ov, UI_AMBER if selected else UI_BORDER, rect,
                                 2 if selected else 1, border_radius=10)
            if selected:
                pygame.draw.rect(ov, UI_AMBER, rect.inflate(-2, -2), 2, border_radius=8)

            draw_sprite(ov, frames[sd["sprite"]], (rect.centerx, rect.centery + 1), size=34,
                        alpha=65 if locked else (255 if afford else 110))

            # key badge (1..9, 0)
            key_lbl = str((i + 1) % 10)
            kb = pygame.Rect(rect.x + 2, rect.y + 2, 15, 15)
            pygame.draw.rect(ov, (10, 14, 28, 232), kb, border_radius=4)
            draw_text(ov, key_lbl, (kb.centerx, kb.centery - 1), 12,
                      UI_AMBER if selected else UI_MUTED, anchor="center", bold=True)

            # bottom chip: LOCK, cost, or TOOL
            if locked:
                chip = pygame.Rect(rect.centerx - 19, rect.bottom - 17, 38, 15)
                pygame.draw.rect(ov, (36, 18, 28, 235), chip, border_radius=6)
                draw_text(ov, "LOCK", (chip.centerx, chip.centery - 1), 10, UI_RED, anchor="center", bold=True)
            elif sd["cost"] > 0:
                ctext = str(sd["cost"])
                tw = text_width(ctext, 12, True)
                chip = pygame.Rect(rect.right - 3 - tw - 17, rect.bottom - 17, tw + 17, 15)
                pygame.draw.rect(ov, (10, 14, 28, 226), chip, border_radius=6)
                draw_sprite(ov, frames["icon_crystal"], (chip.x + 8, chip.centery), size=12,
                            alpha=255 if afford else 130)
                draw_text(ov, ctext, (chip.x + 15, chip.centery - 1), 12,
                          UI_TEXT if afford else UI_RED, anchor="midleft", bold=True)
            else:
                chip = pygame.Rect(rect.centerx - 18, rect.bottom - 17, 36, 15)
                pygame.draw.rect(ov, (10, 14, 28, 226), chip, border_radius=6)
                draw_text(ov, "TOOL", (chip.centerx, chip.centery - 1), 10, UI_MUTED, anchor="center", bold=True)

        # compact dash cooldown & zoom indicator right above hotbar
        dp = pygame.Rect(r.right - 148, r.y - 24, 148, 20)
        pygame.draw.rect(ov, (14, 20, 38, 210), dp, border_radius=7)
        ready = g.player.dash_cd <= 0.0
        frac = 1.0 - min(1.0, g.player.dash_cd / max(0.01, DASH_COOLDOWN))
        bar(ov, dp.inflate(-4, -4), frac, UI_CYAN if ready else (90, 128, 176), bg=(20, 28, 52, 220))
        lbl = "SHIFT: DASH" if ready else "DASH %.1fs" % g.player.dash_cd
        draw_text(ov, lbl, (dp.centerx, dp.centery - 1), 12, (12, 20, 34) if ready else UI_TEXT,
                  anchor="center", bold=True)
        if abs(g.zoom - 1.0) > 0.02:
            zp = pygame.Rect(r.x, r.y - 24, 88, 20)
            pygame.draw.rect(ov, (14, 20, 38, 210), zp, border_radius=7)
            draw_text(ov, "ZOOM %d%%" % int(round(g.zoom * 100)), (zp.centerx, zp.centery - 1),
                      12, UI_MUTED, anchor="center", bold=True)

    # ----------------------------------------------------------- context card
    def _draw_context(self, ov, g, frames):
        r = self.ctx_panel
        skin_panel(ov, r, variant="navy")
        t = g.selected_tower
        if t is not None and t.alive:
            self._draw_tower_card(ov, g, frames, r, t)
        else:
            self._draw_guide(ov, r, frames)

    def _draw_guide(self, ov, r, frames):
        draw_text(ov, "PROSPECTOR'S GUIDE", (r.x + 14, r.y + 10), 19, UI_AMBER, bold=True)
        rows = (
            ("WASD / ARROWS", "Move around the island"),
            ("SPACE / LMB", "Mine the highlighted node"),
            ("1 - 5", "Pick tool, tower or repair"),
            ("LMB", "Build · pickaxe-click a tower"),
            ("U / X", "Upgrade / sell selected tower"),
            ("ENTER", "Call next wave early (+%d)" % EARLY_CALL_BONUS),
            ("P / M / RMB", "Pause · mute · cancel"),
        )
        y = r.y + 36
        for key, desc in rows:
            draw_text(ov, key, (r.x + 14, y), 15, (208, 222, 250), bold=True)
            draw_text(ov, desc, (r.x + 128, y), 15, UI_MUTED)
            y += 17.5

    def _draw_tower_card(self, ov, g, frames, r, t):
        draw_text(ov, t.defn["name"].upper(), (r.x + 14, r.y + 10), 23, UI_TEXT, bold=True)
        # level pips
        for i in range(3):
            cx = r.right - 20 - (2 - i) * 17
            cy = r.y + 22
            filled = i < t.level
            pygame.draw.circle(ov, UI_AMBER if filled else (48, 60, 96), (cx, cy), 5)
            pygame.draw.circle(ov, (18, 22, 40), (cx, cy), 5, 1)
            if filled:
                pygame.draw.circle(ov, (255, 236, 176), (cx - 1, cy - 1), 1.8)

        if t.kind == "frost":
            stats = "DMG %d   RNG %.1f   SLOW %ds" % (
                t.stat("damage"), t.stat("range"), int(round(t.stat("slow_time"))))
        elif t.kind == "mortar":
            stats = "DMG %d   RNG %.1f   SPLASH %.1f" % (
                t.stat("damage"), t.stat("range"), t.stat("splash"))
        elif t.kind == "tesla":
            stats = "DMG %d   RNG %.1f   CHAIN %d" % (
                t.stat("damage"), t.stat("range"), int(t.stat("chain")))
        elif t.kind == "laser":
            stats = "BEAM %d/t   RNG %.1f   RAMP %.1fx" % (
                t.stat("damage"), t.stat("range"), max(1.0, t.laser_ramp))
        elif t.kind == "trap":
            stats = "BURN %d   RNG %.1f   SLOW" % (
                t.stat("damage"), t.stat("range"))
        elif t.kind == "harvester":
            stats = "+%d CRYSTALS   EVERY %.1fs" % (
                int(t.stat("yield")), t.stat("cooldown"))
        elif t.kind == "wall":
            stats = "BARRICADE   HP %d / %d" % (t.hp, t.max_hp)
        else:
            stats = "DMG %d   RNG %.1f   RATE %.2fs" % (
                t.stat("damage"), t.stat("range"), t.stat("cooldown"))
        if t.buffed and t.kind != "wall":
            stats += "  ·  +20%"
        draw_text(ov, stats, (r.x + 14, r.y + 42), 16, (180, 194, 228))

        # hp bar
        draw_text(ov, "HP", (r.x + 14, r.y + 68), 14, UI_MUTED, bold=True)
        frac = t.hp / t.max_hp
        col = UI_GREEN if frac > 0.5 else (UI_AMBER if frac > 0.25 else UI_RED)
        bar(ov, pygame.Rect(r.x + 40, r.y + 70, r.w - 54, 10), frac, col, border=(8, 12, 24, 180))

        if t.level < 3:
            draw_text(ov, "NEXT LV %d:  DMG %d   RNG %.1f" % (
                t.level + 1, t.defn["damage"][t.level], t.defn["range"][t.level]),
                (r.x + 14, r.y + 88), 15, (128, 160, 204))
        else:
            draw_text(ov, "MAX LEVEL REACHED", (r.x + 14, r.y + 88), 15, UI_GOLD, bold=True)

        # buttons (Kenney UI Pack skins: green = upgrade, yellow = sell, navy = disabled)
        cost = t.upgrade_cost
        if cost is None:
            self._button(ov, self.btn_upgrade, "MAX LEVEL", None, "U", enabled=False, hover=False)
        else:
            can = g.crystals >= cost
            hover = self.btn_upgrade.collidepoint(g.mouse) and g.state == "playing"
            self._button(ov, self.btn_upgrade, "UPGRADE", cost, "U",
                         enabled=can, hover=hover, color="Green")
        hover = self.btn_sell.collidepoint(g.mouse) and g.state == "playing"
        self._button(ov, self.btn_sell, "SELL  +%d" % t.sell_value, None, "X",
                     enabled=True, hover=hover, color="Yellow", icon="icon_coin")

    def _button(self, ov, rect, label, cost, key, enabled=True, hover=True, color="Green", icon=None):
        frames = self.game.sheet
        ink = (18, 24, 40)
        if enabled:
            button_skin(ov, rect, color=color, hover=hover)
            col = ink
        else:
            button_skin(ov, rect, color="Grey", hover=False, tint=(52, 62, 94))
            col = (172, 184, 214)
        tw = text_width(label, 16, True)
        total = tw + (28 if cost is not None else 0) + (24 if icon else 0)
        x = rect.centerx - total // 2 - 11
        if icon:
            spr = mult_sprite(frames[icon], ink) if enabled else frames[icon]
            draw_sprite(ov, spr, (x + 9, rect.centery), size=20, alpha=255 if enabled else 130)
            x += 24
        draw_text(ov, label, (x, rect.centery - 1), 16, col, anchor="midleft", bold=True)
        x += tw + 4
        if cost is not None:
            spr = mult_sprite(frames["icon_crystal"], ink) if enabled else frames["icon_crystal"]
            draw_sprite(ov, spr, (x + 9, rect.centery), size=18, alpha=255 if enabled else 130)
            draw_text(ov, str(cost), (x + 19, rect.centery - 1), 16,
                      col if enabled else UI_RED, anchor="midleft", bold=True)
        # key hint badge
        kb = pygame.Rect(rect.right - 22, rect.centery - 9, 18, 18)
        pygame.draw.rect(ov, (16, 22, 38, 235) if enabled else (12, 16, 30, 220), kb, border_radius=5)
        draw_text(ov, key, (kb.centerx, kb.centery - 1), 13,
                  (236, 240, 250) if enabled else UI_MUTED, anchor="center", bold=True)

    # ------------------------------------------------------------- tooltips
    def _tooltip_box(self, ov, title, lines, x, y, title_col=UI_AMBER, width=None):
        """Draw a tooltip at (x, y) clamped inside the screen."""
        lw = max([text_width(title, 20, True)] + [text_width(l, 16) for l in lines])
        w = width or max(210, lw + 32)
        h = 38 + len(lines) * 19 + 8
        x = max(14, min(x, WIDTH - 14 - w))
        y = max(14, min(y, HEIGHT - 14 - h))
        rect = pygame.Rect(x, y, w, h)
        skin_panel(ov, rect, variant="navy", shadow=True)
        draw_text(ov, title, (rect.x + 16, rect.y + 10), 20, title_col, bold=True)
        for i, line in enumerate(lines):
            draw_text(ov, line, (rect.x + 16, rect.y + 38 + i * 19), 16, (206, 216, 240))
        return rect

    def _draw_tooltips(self, ov, g, frames):
        # hotbar hover tooltip sits above the hotbar
        idx = self.hit_slot(g.mouse)
        if idx is not None:
            sd = SLOTS[idx]
            lines = sd["desc"].split("\n")
            if sd["kind"] == "build":
                d = BUILD_DEFS[sd["id"]]
                if not is_building_unlocked(sd["id"], g.unlocked_tech):
                    lines = lines[:2] + ["LOCKED — unlock in Tech Tree (T)"]
                else:
                    if sd["id"] == "tesla":
                        stat_line = "DMG %d · CHAIN %d · RNG %.1f" % (d["damage"][0], d["chain"][0], d["range"][0])
                    elif sd["id"] == "laser":
                        stat_line = "BEAM %d/t · RNG %.1f · RAMPING" % (d["damage"][0], d["range"][0])
                    elif sd["id"] == "trap":
                        stat_line = "BURN %d · SLOW · WALKABLE" % d["damage"][0]
                    elif sd["id"] == "harvester":
                        stat_line = "+%d crystals / %.1fs · HP %d" % (d["yield"][0], d["cooldown"][0], d["hp"][0])
                    elif sd["id"] == "wall":
                        stat_line = "BLOCKER · HP %d" % d["hp"][0]
                    else:
                        stat_line = "DMG %d · RNG %.1f · HP %d" % (d["damage"][0], d["range"][0], d["hp"][0])
                    ess = int(d.get("essence_cost", 0))
                    cost_line = ("Cost: %d Crystals + %d Essence" % (d["costs"][0], ess)) if ess > 0 else ("Cost: %d Crystals" % d["costs"][0])
                    lines = lines[:2] + [stat_line, cost_line]
            afford = (sd["kind"] == "tool") or (
                (sd["kind"] != "build" or is_building_unlocked(sd["id"], g.unlocked_tech))
                and g.crystals >= sd["cost"] and g.essence >= int(sd.get("essence", 0))
            )
            title = sd["name"] + ("  (%d)" % sd["cost"] if sd["cost"] > 0 else "")
            lw = max([text_width(title, 20, True)] + [text_width(l, 16) for l in lines])
            w = max(230, lw + 32)
            sr = self.slot_rects[idx]
            x = min(max(sr.centerx - w // 2, 14), WIDTH - 14 - w)
            y = self.hotbar_panel.y - (38 + len(lines) * 19 + 8) - 10
            self._tooltip_box(ov, title, lines, x, y,
                              title_col=UI_AMBER if afford else UI_RED, width=w)
            return

        if g.slot != 0:
            return
        ht = g.hover_tile
        if ht is None:
            return

        # hovering a crystal node with the pickaxe
        node = g.world.node_at.get(ht)
        if node is not None:
            d = math.hypot(node["x"] + 0.5 - g.player.x, node["y"] + 0.5 - g.player.y)
            lines = ["%d shards left" % node["charges"],
                     "Hold SPACE or LMB to mine" if d <= MINE_RANGE else "Walk closer to mine"]
            self._tooltip_box(ov, "Crystal Node", lines, g.mouse[0] + 18, g.mouse[1] + 18,
                              title_col=UI_CYAN)
            return

        # hovering a tower with the pickaxe
        for t in g.towers:
            if (t.x, t.y) == ht:
                lines = ["Level %d  ·  HP %d/%d" % (t.level, t.hp, t.max_hp),
                         "Click to inspect / upgrade"]
                self._tooltip_box(ov, t.defn["name"], lines, g.mouse[0] + 18, g.mouse[1] + 18)
                return

    # ---------------------------------------------------------------- banner
    def _draw_banner(self, ov):
        b = self.banner
        if b is None:
            return
        t = b["t"]
        life = b["life"]
        if t >= life:
            return
        fade_in = min(1.0, t / 0.20)
        fade_out = min(1.0, (life - t) / 0.38)
        a = int(255 * min(fade_in, fade_out))
        if a <= 0:
            return
        scale = 1.0 + 0.22 * max(0.0, 1.0 - t / 0.26)
        img = render_text(b["title"], 70, b["color"], True, display=True)
        w, h = img.get_size()
        if scale > 1.01:
            img = pygame.transform.smoothscale(img, (int(w * scale), int(h * scale)))
            w, h = img.get_size()
        cx, cy = WIDTH // 2, 168
        strip_w = max(w + 120, 420)
        strip = pygame.Rect(cx - strip_w // 2, cy - 62, strip_w, 122 if b["sub"] else 104)
        pygame.draw.rect(ov, (8, 10, 22, int(150 * a / 255)), strip, border_radius=18)
        pygame.draw.rect(ov, (*b["color"][:3], int(90 * a / 255)), (strip.x, strip.y, strip.w, 2))
        pygame.draw.rect(ov, (*b["color"][:3], int(90 * a / 255)), (strip.x, strip.bottom - 2, strip.w, 2))
        img2 = img.copy()
        img2.set_alpha(a)
        ov.blit(img2, img2.get_rect(center=(cx, cy)))
        if b["sub"]:
            draw_text(ov, b["sub"], (cx, cy + 46), 22, (226, 234, 252), anchor="center", alpha=a)

    # ------------------------------------------------------ overlay screens
    def _controls_card(self, ov, rect, title="HOW TO PLAY"):
        skin_panel(ov, rect, variant="navy")
        draw_text(ov, title, (rect.centerx, rect.y + 16), 22, UI_AMBER, anchor="midtop", bold=True)
        left = [
            ("WASD / ARROWS", "Move around the island"),
            ("SPACE / LMB", "Mine the highlighted node"),
            ("1 - 5", "Pick tool, tower or repair"),
            ("M", "Mute music & sound effects"),
        ]
        right = [
            ("LMB", "Build · click a tower to inspect"),
            ("U / X", "Upgrade / sell selected tower"),
            ("ENTER", "Call next wave early (+%d)" % EARLY_CALL_BONUS),
            ("P / RMB", "Pause · cancel selection"),
        ]
        split = 392
        y0 = rect.y + 52
        for i, (k, v) in enumerate(left):
            y = y0 + i * 25
            draw_text(ov, k, (rect.x + 18, y), 14, (208, 222, 250), bold=True)
            draw_text(ov, v, (rect.x + 144, y), 14, UI_MUTED)
        for i, (k, v) in enumerate(right):
            y = y0 + i * 25
            x = rect.x + 18 + split
            draw_text(ov, k, (x, y), 14, (208, 222, 250), bold=True)
            draw_text(ov, v, (x + 74, y), 14, UI_MUTED)

    def _stats_rows(self, ov, g, rect, rows):
        skin_panel(ov, rect, variant="navy")
        y = rect.y + 18
        for label, value in rows:
            draw_text(ov, label.upper(), (rect.x + 24, y), 17, UI_MUTED, bold=True)
            draw_text(ov, value, (rect.right - 24, y), 18, UI_TEXT, anchor="topright", bold=True)
            y += 30

    def _draw_star(self, ov, cx, cy, r_outer, filled=True):
        pts = []
        r_inner = r_outer * 0.45
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            r = r_outer if i % 2 == 0 else r_inner
            pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
        if filled:
            pygame.draw.polygon(ov, UI_GOLD, pts)
            pygame.draw.polygon(ov, (255, 240, 180), pts, 1)
        else:
            pygame.draw.polygon(ov, (34, 42, 68), pts)
            pygame.draw.polygon(ov, (74, 88, 126), pts, 1)

    def _draw_level_select(self, ov, g, frames):
        pygame.draw.rect(ov, (8, 10, 22, 188), (0, 0, WIDTH, HEIGHT))
        total_stars = sum(g.progress.values())
        max_stars = len(LEVELS) * 3
        draw_text(ov, "CAMPAIGN", (WIDTH // 2 + 3, 36 + 4), 68, (8, 10, 22), anchor="midtop", bold=True, display=True)
        draw_text(ov, "CAMPAIGN", (WIDTH // 2, 36), 68, UI_AMBER, anchor="midtop", bold=True, display=True)
        draw_text(ov, "24 levels across Easy, Medium & Hard   ·   Stars: %d / %d" % (total_stars, max_stars),
                  (WIDTH // 2, 104), 19, (200, 214, 242), anchor="midtop")

        # difficulty tabs
        for diff in DIFFICULTIES:
            rect = self.ls_tab_rects[diff]
            meta = DIFFICULTY_META[diff]
            lvl_list = levels_for_difficulty(diff)
            cleared = sum(1 for lv in lvl_list if g.progress.get(lv.id, 0) > 0)
            active = (g.select_diff == diff)
            hover = rect.collidepoint(g.mouse)
            skin_panel(
                ov, rect,
                variant="navy",
                accent=meta["color"] if (active or hover) else None,
                accent_width=3 if active else 2,
                shadow=active,
            )
            label = "%s  (%d/%d)" % (meta["label"], cleared, len(lvl_list))
            col = meta["color"] if active else (UI_TEXT if hover else UI_MUTED)
            draw_text(ov, label, (rect.centerx, rect.centery - 1), 22, col, anchor="center", bold=True)

        # 4x2 level cards
        lvl_list = levels_for_difficulty(g.select_diff)
        dmeta = DIFFICULTY_META[g.select_diff]
        for i, lv in enumerate(lvl_list):
            rect = self.ls_card_rects[i]
            selected = (i == g.select_idx)
            hover = rect.collidepoint(g.mouse)
            stars = g.progress.get(lv.id, 0)
            if selected:
                pygame.draw.rect(ov, (*dmeta["color"][:3], 55), rect.inflate(8, 8), border_radius=14)
            skin_panel(
                ov, rect,
                variant="navy",
                accent=dmeta["color"] if selected else (UI_BORDER_HI if hover else None),
                accent_width=3 if selected else 1,
                shadow=selected,
            )
            # level badge
            badge = pygame.Rect(rect.x + 12, rect.y + 12, 68, 22)
            pygame.draw.rect(ov, (14, 20, 38, 220), badge, border_radius=6)
            draw_text(ov, "LVL %02d" % lv.id, (badge.centerx, badge.centery - 1), 15,
                      dmeta["color"], anchor="center", bold=True)
            # 3 stars
            for s in range(3):
                self._draw_star(ov, rect.right - 20 - (2 - s) * 20, rect.y + 23, 8, filled=(s < stars))

            # name & terrain tag
            draw_text(ov, lv.name, (rect.x + 14, rect.y + 46), 21, UI_TEXT, bold=True)
            lm = lv.landmark.replace("_", " ").upper() if lv.landmark != "none" else "OPEN"
            draw_text(ov, "%s · %s" % (lv.archetype.upper(), lm), (rect.x + 14, rect.y + 76), 14, UI_MUTED)

            # compact stat chips
            chips = [
                ("%dW" % lv.waves, UI_AMBER),
                ("%dP" % lv.portal_count, (214, 140, 255)),
                ("%d" % lv.start_crystals, UI_CYAN),
                ("%dHP" % lv.core_hp, UI_GREEN),
            ]
            cx = rect.x + 12
            cy = rect.bottom - 36
            for text, col in chips:
                tw = text_width(text, 13, True)
                cw = tw + 14
                chip = pygame.Rect(cx, cy, cw, 22)
                pygame.draw.rect(ov, (12, 18, 34, 220), chip, border_radius=6)
                draw_text(ov, text, (chip.centerx, chip.centery - 1), 13, col, anchor="center", bold=True)
                cx += cw + 6

            if stars > 0:
                draw_text(ov, "CLEARED", (rect.right - 14, rect.bottom - 52), 12, UI_GREEN,
                          anchor="topright", bold=True)

        # detail bar
        lv = g._selected_level_def()
        dr = self.ls_detail_rect
        skin_panel(ov, dr, variant="navy", accent=dmeta["color"], accent_width=2)
        draw_text(ov, "LVL %d  ·  %s" % (lv.id, lv.name.upper()), (dr.x + 22, dr.y + 18), 26,
                  UI_TEXT, bold=True)
        draw_text(ov, dmeta["label"], (dr.x + 22, dr.y + 52), 15, dmeta["color"], bold=True)
        draw_text(ov, lv.desc, (dr.x + 100, dr.y + 51), 17, (206, 218, 244))
        stats = (
            "Waves: %d   ·   Portals: %d   ·   Nodes: %d   ·   Start: %d crystals   ·   Core: %d HP   ·   Speed: %.2fx"
            % (lv.waves, lv.portal_count, lv.node_count, lv.start_crystals, lv.core_hp, lv.enemy_speed_mult)
        )
        draw_text(ov, stats, (dr.x + 22, dr.y + 84), 15, UI_MUTED)

        # action buttons
        play_hover = self.ls_play_btn.collidepoint(g.mouse)
        button_skin(ov, self.ls_play_btn, color="Green", hover=play_hover)
        draw_text(ov, "PLAY LEVEL", (self.ls_play_btn.centerx, self.ls_play_btn.centery - 1),
                  22, (16, 24, 38), anchor="center", bold=True)

        back_hover = self.ls_back_btn.collidepoint(g.mouse)
        button_skin(ov, self.ls_back_btn, color="Grey", hover=back_hover, tint=(78, 92, 130))
        draw_text(ov, "BACK", (self.ls_back_btn.centerx, self.ls_back_btn.centery - 1),
                  20, UI_TEXT, anchor="center", bold=True)

        draw_text(ov, "TAB / Q / E: difficulty   ·   ARROWS / WASD: select   ·   ENTER: play   ·   ESC: title",
                  (WIDTH // 2, 734), 17, (164, 178, 214), anchor="midtop")

    def _draw_blitz_select(self, ov, g, frames):
        pygame.draw.rect(ov, (8, 10, 22, 188), (0, 0, WIDTH, HEIGHT))
        draw_text(ov, "BLITZ MODE", (WIDTH // 2 + 3, 52 + 4), 76, (8, 10, 22), anchor="midtop", bold=True, display=True)
        draw_text(ov, "BLITZ MODE", (WIDTH // 2, 52), 76, UI_CYAN, anchor="midtop", bold=True, display=True)
        draw_text(ov, "Survive the countdown against non-stop escalating slimes",
                  (WIDTH // 2, 134), 21, (200, 214, 242), anchor="midtop")

        for diff in DIFFICULTIES:
            rect = self.bz_card_rects[diff]
            bp = BLITZ_PRESETS[diff]
            meta = DIFFICULTY_META[diff]
            selected = (g.blitz_diff == diff)
            hover = rect.collidepoint(g.mouse)
            rec = g.blitz_progress.get(diff, {})
            cleared = bool(rec.get("cleared", False))
            stars = int(rec.get("best_stars", 0))
            best_t = float(rec.get("best_time", 0.0))

            if selected:
                pygame.draw.rect(ov, (*meta["color"][:3], 60), rect.inflate(10, 10), border_radius=16)
            skin_panel(
                ov, rect,
                variant="navy",
                accent=meta["color"] if selected else (UI_BORDER_HI if hover else None),
                accent_width=3 if selected else 1,
                shadow=selected,
            )

            draw_text(ov, meta["label"], (rect.centerx, rect.y + 24), 26, meta["color"],
                      anchor="midtop", bold=True)
            draw_text(ov, _fmt_clock(bp.duration), (rect.centerx, rect.y + 62), 54, UI_TEXT,
                      anchor="midtop", bold=True, display=True)

            for s in range(3):
                self._draw_star(ov, rect.centerx + (s - 1) * 28, rect.y + 132, 10, filled=(s < stars))

            if cleared:
                status_txt, status_col = "CLEARED!", UI_GREEN
            elif best_t > 0:
                status_txt, status_col = "BEST: %s" % _fmt_clock(best_t), UI_AMBER
            else:
                status_txt, status_col = "NOT CLEARED", UI_MUTED
            draw_text(ov, status_txt, (rect.centerx, rect.y + 156), 15, status_col,
                      anchor="midtop", bold=True)

            stats_lines = [
                "%d Portals  ·  %d Nodes" % (bp.portal_count, bp.node_count),
                "%d Start Crystals  ·  %d HP" % (bp.start_crystals, bp.core_hp),
                "+%d crystals every %.0fs" % (int(bp.crystal_trickle), bp.trickle_interval),
            ]
            y = rect.y + 194
            for line in stats_lines:
                draw_text(ov, line, (rect.centerx, y), 15, (194, 208, 238), anchor="midtop")
                y += 24

        sel_bp = BLITZ_PRESETS[g.blitz_diff]
        draw_text(ov, sel_bp.desc, (WIDTH // 2, 520), 19, (214, 224, 246), anchor="midtop")

        play_hover = self.bz_play_btn.collidepoint(g.mouse)
        button_skin(ov, self.bz_play_btn, color="Green", hover=play_hover)
        draw_text(ov, "START BLITZ", (self.bz_play_btn.centerx, self.bz_play_btn.centery - 1),
                  22, (16, 24, 38), anchor="center", bold=True)

        back_hover = self.bz_back_btn.collidepoint(g.mouse)
        button_skin(ov, self.bz_back_btn, color="Grey", hover=back_hover, tint=(78, 92, 130))
        draw_text(ov, "BACK", (self.bz_back_btn.centerx, self.bz_back_btn.centery - 1),
                  20, UI_TEXT, anchor="center", bold=True)

        draw_text(ov, "LEFT / RIGHT: difficulty   ·   ENTER: start   ·   ESC: title",
                  (WIDTH // 2, 668), 17, (164, 178, 214), anchor="midtop")

    def _draw_tech_tree(self, ov, g, frames):
        pygame.draw.rect(ov, (8, 10, 22, 196), (0, 0, WIDTH, HEIGHT))
        tp_total = total_tp_earned(g.progress, g.blitz_progress)
        tp_avail = g.available_tp()
        draw_text(ov, "TECH TREE", (WIDTH // 2 + 3, 30 + 4), 68, (8, 10, 22), anchor="midtop", bold=True, display=True)
        draw_text(ov, "TECH TREE", (WIDTH // 2, 30), 68, UI_AMBER, anchor="midtop", bold=True, display=True)
        draw_text(ov, "Available: %d TP   ·   Total Earned: %d TP   ·   Unlocked: %d / %d"
                  % (tp_avail, tp_total, len(g.unlocked_tech), len(TECH_NODES)),
                  (WIDTH // 2, 98), 19, (204, 218, 246), anchor="midtop")

        # prerequisite vertical connectors
        for bi, branch in enumerate(BRANCHES):
            bcol = BRANCH_META[branch]["color"]
            nodes = nodes_for_branch(branch)
            # column header
            hdr_r = self.tech_node_rects[(bi, 0)]
            draw_text(ov, BRANCH_META[branch]["label"], (hdr_r.centerx, 148), 20, bcol,
                      anchor="midtop", bold=True)
            for ti in range(len(nodes) - 1):
                r1 = self.tech_node_rects[(bi, ti)]
                r2 = self.tech_node_rects[(bi, ti + 1)]
                lit = nodes[ti].id in g.unlocked_tech
                pygame.draw.line(ov, bcol if lit else (64, 78, 114),
                                 (r1.centerx, r1.bottom), (r2.centerx, r2.top), 3)

        # node cards
        for bi, branch in enumerate(BRANCHES):
            bcol = BRANCH_META[branch]["color"]
            nodes = nodes_for_branch(branch)
            for ti, node in enumerate(nodes):
                rect = self.tech_node_rects[(bi, ti)]
                unlocked = node.id in g.unlocked_tech
                ready, status_lbl = can_unlock_tech(node.id, g.unlocked_tech, tp_avail)
                selected = (bi == g.tech_branch_idx and ti == g.tech_tier_idx)
                hover = rect.collidepoint(g.mouse)
                accent = bcol if (unlocked or selected) else (UI_BORDER_HI if (ready or hover) else None)
                if selected:
                    pygame.draw.rect(ov, (*bcol[:3], 52), rect.inflate(8, 8), border_radius=14)
                skin_panel(
                    ov, rect,
                    variant="navy",
                    accent=accent,
                    accent_width=3 if selected else (2 if unlocked else 1),
                    shadow=selected or unlocked,
                )
                # tier pill
                tpill = pygame.Rect(rect.x + 10, rect.y + 10, 32, 20)
                pygame.draw.rect(ov, (14, 20, 38, 225), tpill, border_radius=5)
                draw_text(ov, "T%d" % node.tier, (tpill.centerx, tpill.centery - 1), 12,
                          bcol if unlocked else UI_MUTED, anchor="center", bold=True)
                # status / cost pill
                ctext = "OWNED" if unlocked else "%d TP" % node.cost
                ccol = UI_GREEN if unlocked else (UI_GOLD if ready else UI_MUTED)
                cw = text_width(ctext, 12, True) + 14
                cpill = pygame.Rect(rect.right - 10 - cw, rect.y + 10, cw, 20)
                pygame.draw.rect(ov, (12, 18, 34, 225), cpill, border_radius=5)
                draw_text(ov, ctext, (cpill.centerx, cpill.centery - 1), 12, ccol, anchor="center", bold=True)

                # building icon if this node unlocks one
                tx = rect.x + 12
                if node.unlocks_building:
                    ic = "icon_" + node.unlocks_building
                    if ic in frames:
                        draw_sprite(ov, frames[ic], (rect.x + 28, rect.y + 56), size=28,
                                    alpha=255 if (unlocked or ready) else 120)
                        tx = rect.x + 48
                draw_text(ov, node.name, (tx, rect.y + 39), 17,
                          UI_TEXT if (unlocked or ready) else (164, 174, 198), bold=True)
                if node.unlocks_building:
                    draw_text(ov, "Unlocks Tower", (tx, rect.y + 62), 12, bcol if unlocked else UI_MUTED)

        # detail bar
        sel = g._selected_tech_node()
        bcol = BRANCH_META[sel.branch]["color"]
        dr = self.tech_detail_rect
        unlocked = sel.id in g.unlocked_tech
        ready, status_lbl = can_unlock_tech(sel.id, g.unlocked_tech, tp_avail)
        skin_panel(ov, dr, variant="navy", accent=bcol, accent_width=2)
        draw_text(ov, "%s  ·  T%d %s" % (sel.name.upper(), sel.tier, BRANCH_META[sel.branch]["label"]),
                  (dr.x + 22, dr.y + 16), 22, UI_TEXT, bold=True)
        draw_text(ov, sel.desc, (dr.x + 22, dr.y + 48), 16, (210, 222, 246))
        status_col = UI_GREEN if unlocked else (UI_GOLD if ready else UI_RED)
        draw_text(ov, "Status: %s" % status_lbl, (dr.x + 22, dr.y + 76), 14, status_col, bold=True)

        if unlocked:
            button_skin(ov, self.tech_unlock_btn, color="Grey", hover=False, tint=(52, 62, 94))
            draw_text(ov, "UNLOCKED", (self.tech_unlock_btn.centerx, self.tech_unlock_btn.centery - 1),
                      19, UI_GREEN, anchor="center", bold=True)
        elif ready:
            button_skin(ov, self.tech_unlock_btn, color="Green", hover=self.tech_unlock_btn.collidepoint(g.mouse))
            draw_text(ov, "UNLOCK (%d TP)" % sel.cost,
                      (self.tech_unlock_btn.centerx, self.tech_unlock_btn.centery - 1),
                      19, (16, 24, 38), anchor="center", bold=True)
        else:
            button_skin(ov, self.tech_unlock_btn, color="Grey", hover=False, tint=(52, 62, 94))
            draw_text(ov, "LOCKED (%d TP)" % sel.cost,
                      (self.tech_unlock_btn.centerx, self.tech_unlock_btn.centery - 1),
                      18, (172, 184, 214), anchor="center", bold=True)

        button_skin(ov, self.tech_back_btn, color="Grey", hover=self.tech_back_btn.collidepoint(g.mouse),
                    tint=(78, 92, 130))
        draw_text(ov, "BACK", (self.tech_back_btn.centerx, self.tech_back_btn.centery - 1),
                  19, UI_TEXT, anchor="center", bold=True)

        draw_text(ov, "ARROWS / WASD: navigate   ·   ENTER: unlock   ·   ESC / T: back",
                  (WIDTH // 2, 740), 17, (164, 178, 214), anchor="midtop")

    def _draw_state_overlay(self, ov, g, frames):
        state = g.state
        if state == "title":
            pygame.draw.rect(ov, (9, 11, 22, 130), (0, 0, WIDTH, HEIGHT))
            draw_text(ov, "ISOMETRIFY", (WIDTH // 2 + 5, 86 + 6), 136, (10, 12, 26), anchor="midtop", bold=True, display=True)
            draw_text(ov, "ISOMETRIFY", (WIDTH // 2, 86), 136, UI_AMBER, anchor="midtop", bold=True, display=True)
            draw_text(ov, "C R Y S T A L   D E F E N S E", (WIDTH // 2, 204), 30, UI_CYAN,
                      anchor="midtop", bold=True, display=True)
            draw_text(ov, "Campaign (24 Levels)  ·  Blitz (Timed Survival)", (WIDTH // 2, 240), 22,
                      (200, 212, 240), anchor="midtop")

            lineup = [
                ("player_se_walk0", 1.0), ("slime_green_2", 1.0), ("slime_purple_2", 1.0),
                ("prop_crystal_4", 1.0), ("slime_brute_2", 1.0), ("bld_spire_2", 1.0),
                ("bld_frost_2", 1.0), ("bld_mortar_2", 1.0), ("slime_king_2", 1.0), ("bld_camp", 1.0),
            ]
            step = 88
            x0 = WIDTH // 2 - (len(lineup) - 1) * step // 2
            for i, (name, _) in enumerate(lineup):
                bob = math.sin(self.time * 2.4 + i * 0.65) * 4.0
                draw_sprite(ov, frames[name], (x0 + i * step, 352 + bob), size=84)

            self._controls_card(ov, pygame.Rect(WIDTH // 2 - 380, 426, 760, 176))
            total_stars = sum(g.progress.values())
            blitz_cleared = sum(1 for r in g.blitz_progress.values() if r.get("cleared"))
            tp_avail = g.available_tp()
            draw_text(ov, "Stars: %d / %d   ·   Blitz: %d / 3   ·   Tech: %d / %d (%d TP)"
                      % (total_stars, len(LEVELS) * 3, blitz_cleared, len(g.unlocked_tech), len(TECH_NODES), tp_avail),
                      (WIDTH // 2, 618), 18, (206, 218, 244), anchor="midtop")

            c_btn = self.title_btn_campaign
            b_btn = self.title_btn_blitz
            t_btn = self.title_btn_tech
            button_skin(ov, c_btn, color="Green", hover=c_btn.collidepoint(g.mouse))
            draw_text(ov, "CAMPAIGN (ENTER)", (c_btn.centerx, c_btn.centery - 9), 19, (16, 24, 38),
                      anchor="center", bold=True)
            draw_text(ov, "24 Levels", (c_btn.centerx, c_btn.centery + 12), 13, (28, 56, 36),
                      anchor="center", bold=True)

            button_skin(ov, b_btn, color="Yellow", hover=b_btn.collidepoint(g.mouse))
            draw_text(ov, "BLITZ (B)", (b_btn.centerx, b_btn.centery - 9), 19, (16, 24, 38),
                      anchor="center", bold=True)
            draw_text(ov, "Timed Survival", (b_btn.centerx, b_btn.centery + 12), 13, (74, 52, 16),
                      anchor="center", bold=True)

            button_skin(ov, t_btn, color="Blue", hover=t_btn.collidepoint(g.mouse))
            draw_text(ov, "TECH TREE (T)", (t_btn.centerx, t_btn.centery - 9), 19, UI_TEXT,
                      anchor="center", bold=True)
            draw_text(ov, "%d TP Available" % tp_avail, (t_btn.centerx, t_btn.centery + 12), 13, (206, 232, 255),
                      anchor="center", bold=True)

            draw_text(ov, "Icons · FX · UI · font: Kenney (kenney.nl, CC0)   ·   atlas: assets/spritesheet_annotated.png",
                      (WIDTH // 2, 752), 17, (150, 164, 198), anchor="midtop")

        elif state == "level_select":
            self._draw_level_select(ov, g, frames)

        elif state == "blitz_select":
            self._draw_blitz_select(ov, g, frames)

        elif state == "tech_tree":
            self._draw_tech_tree(ov, g, frames)

        elif state == "paused":
            pygame.draw.rect(ov, (8, 10, 22, 176), (0, 0, WIDTH, HEIGHT))
            draw_text(ov, "PAUSED", (WIDTH // 2, 160), 112, UI_TEXT, anchor="midtop", bold=True,
                      shadow=(6, 8, 16), display=True)
            if g.mode == MODE_BLITZ:
                dmeta = DIFFICULTY_META[g.blitz_diff]
                draw_text(ov, "BLITZ · %s  (%s LEFT)" % (dmeta["label"], _fmt_clock(g.blitz_remaining)),
                          (WIDTH // 2, 274), 24, dmeta["color"], anchor="midtop", bold=True)
                draw_text(ov, "P / ESC: resume   ·   R: restart   ·   L: blitz   ·   Q: main menu",
                          (WIDTH // 2, 314), 20, (200, 212, 240), anchor="midtop")
                summary = "Tier %d · %s  ·  %d crystals  ·  Core %d/%d" % (
                    g.blitz_tier, g.blitz_tier_label, g.crystals, g.core_hp, g.core_max)
            else:
                lv = g.level_def
                dmeta = DIFFICULTY_META[lv.difficulty]
                draw_text(ov, "LVL %d · %s  (%s)" % (lv.id, lv.name, dmeta["label"]),
                          (WIDTH // 2, 274), 24, dmeta["color"], anchor="midtop", bold=True)
                draw_text(ov, "P / ESC: resume   ·   R: restart   ·   L: campaign   ·   Q: main menu",
                          (WIDTH // 2, 314), 20, (200, 212, 240), anchor="midtop")
                summary = "Wave %d / %d  ·  %d crystals  ·  Camp core %d/%d" % (
                    g.wave, g.waves_to_win, g.crystals, g.core_hp, g.core_max)
            self._controls_card(ov, pygame.Rect(WIDTH // 2 - 380, 374, 760, 176), title="CONTROLS")
            draw_text(ov, summary, (WIDTH // 2, 584), 21, UI_AMBER, anchor="midtop", bold=True)
            mode_lbl = "BLITZ (L)" if g.mode == MODE_BLITZ else "CAMPAIGN (L)"
            pbtns = [
                (self.pause_btn_resume, "RESUME (P)", "Green", None, (16, 24, 38)),
                (self.pause_btn_restart, "RESTART (R)", "Yellow", None, (16, 24, 38)),
                (self.pause_btn_mode, mode_lbl, "Blue", None, UI_TEXT),
                (self.pause_btn_menu, "MAIN MENU (Q)", "Grey", (78, 92, 130), UI_TEXT),
            ]
            for br, lbl, col_name, tint, ink in pbtns:
                button_skin(ov, br, color=col_name, hover=br.collidepoint(g.mouse), tint=tint)
                draw_text(ov, lbl, (br.centerx, br.centery - 1), 16, ink, anchor="center", bold=True)

        elif state in ("victory", "gameover"):
            won = state == "victory"
            if g.mode == MODE_BLITZ:
                dmeta = DIFFICULTY_META[g.blitz_diff]
                if won:
                    pygame.draw.rect(ov, (16, 12, 6, 172), (0, 0, WIDTH, HEIGHT))
                    title, col = "BLITZ SURVIVED!", UI_GOLD
                    sub = "%s (%s) — held the island for %s!" % (
                        g.blitz_preset.name, dmeta["label"], _fmt_clock(g.blitz_preset.duration))
                else:
                    pygame.draw.rect(ov, (22, 8, 14, 176), (0, 0, WIDTH, HEIGHT))
                    title, col = "THE CAMP FELL", UI_RED
                    sub = "%s (%s) — survived %s of %s." % (
                        g.blitz_preset.name, dmeta["label"],
                        _fmt_clock(g.blitz_elapsed), _fmt_clock(g.blitz_preset.duration))
                draw_text(ov, title, (WIDTH // 2 + 4, 96 + 5), 92, (8, 10, 20), anchor="midtop", bold=True, display=True)
                draw_text(ov, title, (WIDTH // 2, 96), 92, col, anchor="midtop", bold=True, display=True)
                draw_text(ov, sub, (WIDTH // 2, 192), 23, (214, 224, 246), anchor="midtop")
                if won:
                    for s in range(3):
                        self._draw_star(ov, WIDTH // 2 + (s - 1) * 56, 234, 20, filled=(s < g.last_stars))
                rect = pygame.Rect(WIDTH // 2 - 250, 294, 500, 218)
                rows = [
                    ("Time survived", _fmt_clock(g.blitz_elapsed)),
                    ("Tier reached", "Tier %d · %s" % (g.blitz_tier, g.blitz_tier_label)),
                    ("Slimes defeated", "%d" % g.kills),
                    ("Crystals mined", "%d" % g.crystals_mined),
                    ("Towers built", "%d" % g.towers_built),
                ]
                self._stats_rows(ov, g, rect, rows)
                if g.blitz_new_best:
                    draw_text(ov, "NEW PERSONAL BEST!", (WIDTH // 2, rect.y - 24), 18, UI_GOLD,
                              anchor="midtop", bold=True)
                if won:
                    btns = [
                        (self.end_btn_primary, "AGAIN (ENTER)", "Green", None, (16, 24, 38)),
                        (self.end_btn_endless, "CAMPAIGN (C)", "Blue", None, UI_TEXT),
                        (self.end_btn_levels, "BLITZ (L)", "Grey", (78, 92, 130), UI_TEXT),
                        (self.end_btn_retry, "TITLE (ESC)", "Yellow", None, (16, 24, 38)),
                    ]
                    for br, lbl, col_name, tint, ink in btns:
                        button_skin(ov, br, color=col_name, hover=br.collidepoint(g.mouse), tint=tint)
                        draw_text(ov, lbl, (br.centerx, br.centery - 1), 16, ink, anchor="center", bold=True)
                else:
                    blink = int(170 + 85 * abs(math.sin(self.time * 2.6)))
                    draw_text(ov, "ENTER / R: retry blitz   ·   L: blitz menu   ·   ESC: main menu",
                              (WIDTH // 2, 560), 24, UI_AMBER, anchor="midtop", bold=True, alpha=blink)
                return

            lv = g.level_def
            dmeta = DIFFICULTY_META[lv.difficulty]
            if won:
                pygame.draw.rect(ov, (16, 12, 6, 172), (0, 0, WIDTH, HEIGHT))
                title, col = "LEVEL %d CLEARED!" % lv.id, UI_GOLD
                sub = "%s (%s) survived all %d waves." % (lv.name, dmeta["label"], g.waves_to_win)
            else:
                pygame.draw.rect(ov, (22, 8, 14, 176), (0, 0, WIDTH, HEIGHT))
                title, col = "THE CAMP FELL", UI_RED
                sub = "%s (%s) fell on wave %d of %d." % (lv.name, dmeta["label"], max(1, g.wave), g.waves_to_win)
            draw_text(ov, title, (WIDTH // 2 + 4, 96 + 5), 92, (8, 10, 20), anchor="midtop", bold=True, display=True)
            draw_text(ov, title, (WIDTH // 2, 96), 92, col, anchor="midtop", bold=True, display=True)
            draw_text(ov, sub, (WIDTH // 2, 192), 23, (214, 224, 246), anchor="midtop")

            if won:
                for s in range(3):
                    self._draw_star(ov, WIDTH // 2 + (s - 1) * 56, 244, 22, filled=(s < g.last_stars))

            rect = pygame.Rect(WIDTH // 2 - 250, 286, 500, 218)
            mins, secs = divmod(int(g.play_time), 60)
            rows = [
                ("Waves cleared", "%d" % g.waves_cleared),
                ("Slimes defeated", "%d" % g.kills),
                ("Crystals mined", "%d" % g.crystals_mined),
                ("Towers built", "%d" % g.towers_built),
                ("Time on the island", "%d:%02d" % (mins, secs)),
            ]
            self._stats_rows(ov, g, rect, rows)
            if g.endless:
                draw_text(ov, "ENDLESS RUN", (WIDTH // 2, rect.y - 22), 18, UI_CYAN, anchor="midtop", bold=True)

            if won:
                has_next = lv.id < len(LEVELS)
                if has_next:
                    btns = [
                        (self.end_btn_primary, "NEXT LVL (ENTER)", "Green", None, (16, 24, 38)),
                        (self.end_btn_endless, "ENDLESS (E)", "Blue", None, UI_TEXT),
                        (self.end_btn_levels, "CAMPAIGN (L)", "Grey", (78, 92, 130), UI_TEXT),
                        (self.end_btn_retry, "RETRY (R)", "Yellow", None, (16, 24, 38)),
                    ]
                else:
                    btns = [
                        (self.end_btn_primary, "ENDLESS (ENTER)", "Green", None, (16, 24, 38)),
                        (self.end_btn_endless, "TITLE (ESC)", "Blue", None, UI_TEXT),
                        (self.end_btn_levels, "CAMPAIGN (L)", "Grey", (78, 92, 130), UI_TEXT),
                        (self.end_btn_retry, "RETRY (R)", "Yellow", None, (16, 24, 38)),
                    ]
                for br, lbl, col_name, tint, ink in btns:
                    button_skin(ov, br, color=col_name, hover=br.collidepoint(g.mouse), tint=tint)
                    draw_text(ov, lbl, (br.centerx, br.centery - 1), 16, ink, anchor="center", bold=True)
            else:
                blink = int(170 + 85 * abs(math.sin(self.time * 2.6)))
                draw_text(ov, "ENTER / R: retry level   ·   L: campaign   ·   ESC: main menu",
                          (WIDTH // 2, 560), 24, UI_AMBER, anchor="midtop", bold=True, alpha=blink)
