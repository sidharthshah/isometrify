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
    COBBLE, STONE, WASTE, HALF_W, HALF_H, MINE_RANGE, WAVES_TO_WIN, EARLY_CALL_BONUS,
    FIRST_BUILD_TIME, BUILD_TIME,
)
from ui import (
    draw_text, text_width, render_text, panel, bar, draw_sprite, skin_panel, button_skin,
    slot_skin, mult_sprite,
)
from settings import (
    UI_PANEL, UI_BORDER, UI_BORDER_HI, UI_TEXT, UI_MUTED, UI_AMBER,
    UI_CYAN, UI_GREEN, UI_RED, UI_GOLD,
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
        self.crystal_panel = pygame.Rect(WIDTH - PAD - 188, PAD, 188, 54)
        self.minimap_panel = pygame.Rect(WIDTH - PAD - 188, PAD + 54 + 8, 188, 214)
        self.map_rect = pygame.Rect(self.minimap_panel.x + 10, self.minimap_panel.y + 34, 168, 168)
        self.map_cell = self.map_rect.w / float(WORLD_SIZE)

        self.slot_size = 66
        self.slot_gap = 8
        hb_w = 5 * self.slot_size + 4 * self.slot_gap + 20
        self.hotbar_panel = pygame.Rect(WIDTH // 2 - hb_w // 2, HEIGHT - PAD - 86, hb_w, 86)
        self.slot_rects = []
        for i in range(5):
            x = self.hotbar_panel.x + 10 + i * (self.slot_size + self.slot_gap)
            y = self.hotbar_panel.y + 10
            self.slot_rects.append(pygame.Rect(x, y, self.slot_size, self.slot_size))

        self.ctx_panel = pygame.Rect(PAD, HEIGHT - PAD - 164, 344, 164)
        self.btn_upgrade = pygame.Rect(self.ctx_panel.x + 12, self.ctx_panel.bottom - 48, 154, 36)
        self.btn_sell = pygame.Rect(self.ctx_panel.right - 12 - 154, self.ctx_panel.bottom - 48, 154, 36)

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
        if g.state != "title":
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
        draw_text(ov, "CAMP CORE", (r.x + 82, r.y + 11), 18, UI_MUTED, bold=True)
        draw_text(ov, "%d / %d" % (g.core_hp, g.core_max), (r.right - 16, r.y + 11), 18,
                  UI_RED if g.core_flash > 0 else UI_TEXT, anchor="topright", bold=True)
        bar(ov, pygame.Rect(r.x + 82, r.y + 42, r.w - 98, 16), frac, col, border=(8, 12, 24, 200))

    # -------------------------------------------------------- top-centre wave
    def _draw_wave(self, ov, g, frames):
        r = self.wave_panel
        skin_panel(ov, r, variant="navy")
        if g.phase == "build":
            title = "GET READY" if g.wave == 0 else "WAVE %d CLEARED" % g.wave
            total = FIRST_BUILD_TIME if g.wave == 0 else BUILD_TIME
            frac = 1.0 - max(0.0, g.phase_t) / total
            col = UI_AMBER
            draw_text(ov, title, (r.x + 18, r.y + 9), 25, UI_AMBER, bold=True)
            draw_text(ov, "WAVE %d IN %ss" % (g.wave + 1, _fmt_secs(g.phase_t)),
                      (r.right - 18, r.y + 12), 17, UI_MUTED, anchor="topright", bold=True)
            bar(ov, pygame.Rect(r.x + 18, r.y + 40, r.w - 36, 12), frac, col, border=(8, 12, 24, 190))
            draw_text(ov, "ENTER: call wave early  (+%d crystals)" % EARLY_CALL_BONUS,
                      (r.x + 18, r.y + 57), 16, (176, 188, 220))
        else:
            remaining = len(g.enemies) + len(g.pending)
            total = max(1, g.wave_total)
            frac = 1.0 - remaining / total
            boss_fight = any(e.boss and e.alive for e in g.enemies)
            col = UI_RED if boss_fight else UI_AMBER
            if g.endless or g.wave > WAVES_TO_WIN:
                title = "WAVE %d" % g.wave
            else:
                title = "WAVE %d / %d" % (g.wave, WAVES_TO_WIN)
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

    # ----------------------------------------------------- top-right crystals
    def _draw_crystals(self, ov, g, frames):
        r = self.crystal_panel
        flash = self.insufficient_flash > 0 and int(self.insufficient_flash * 20) % 2 == 0
        skin_panel(ov, r, variant="navy", accent=UI_RED if flash else None)
        pulse = self.crystal_pulse > 0
        size = 46 if pulse else 42
        draw_sprite(ov, frames["icon_crystal"], (r.x + 30, r.y + r.height // 2), size=size)
        draw_text(ov, "CRYSTALS", (r.x + 58, r.y + 9), 15, UI_MUTED, bold=True)
        num_col = UI_CYAN if pulse else UI_TEXT
        draw_text(ov, str(g.crystals), (r.x + 58, r.y + 22), 30, num_col, bold=True)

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
            afford = sd["kind"] == "tool" or g.crystals >= sd["cost"]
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

            draw_sprite(ov, frames[sd["sprite"]], (rect.centerx, rect.centery + 1), size=46,
                        alpha=255 if afford else 110)

            # key badge
            kb = pygame.Rect(rect.x + 4, rect.y + 4, 18, 18)
            pygame.draw.rect(ov, (10, 14, 28, 232), kb, border_radius=5)
            draw_text(ov, str(i + 1), (kb.centerx, kb.centery - 1), 16,
                      UI_AMBER if selected else UI_MUTED, anchor="center", bold=True)

            # bottom chip: cost or TOOL
            if sd["cost"] > 0:
                ctext = str(sd["cost"])
                tw = text_width(ctext, 15, True)
                chip = pygame.Rect(rect.right - 6 - tw - 25, rect.bottom - 21, tw + 25, 18)
                pygame.draw.rect(ov, (10, 14, 28, 226), chip, border_radius=8)
                draw_sprite(ov, frames["icon_crystal"], (chip.x + 11, chip.centery), size=16,
                            alpha=255 if afford else 130)
                draw_text(ov, ctext, (chip.x + 20, chip.centery - 1), 15,
                          UI_TEXT if afford else UI_RED, anchor="midleft", bold=True)
            else:
                chip = pygame.Rect(rect.centerx - 22, rect.bottom - 21, 44, 18)
                pygame.draw.rect(ov, (10, 14, 28, 226), chip, border_radius=8)
                draw_text(ov, "TOOL", (chip.centerx, chip.centery - 1), 13, UI_MUTED, anchor="center", bold=True)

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
        else:
            stats = "DMG %d   RNG %.1f   RATE %.2fs" % (
                t.stat("damage"), t.stat("range"), t.stat("cooldown"))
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
                lines = lines[:2] + [
                    "DMG %d · RNG %.1f · HP %d" % (d["damage"][0], d["range"][0], d["hp"][0]),
                    "Upgrade costs: %d, %d" % (d["costs"][1], d["costs"][2]),
                ]
            afford = sd["kind"] == "tool" or g.crystals >= sd["cost"]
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
        img = render_text(b["title"], 70, b["color"], True)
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

    def _draw_state_overlay(self, ov, g, frames):
        state = g.state
        if state == "title":
            pygame.draw.rect(ov, (9, 11, 22, 130), (0, 0, WIDTH, HEIGHT))
            draw_text(ov, "ISOMETRIFY", (WIDTH // 2 + 5, 86 + 6), 136, (10, 12, 26), anchor="midtop", bold=True)
            draw_text(ov, "ISOMETRIFY", (WIDTH // 2, 86), 136, UI_AMBER, anchor="midtop", bold=True)
            draw_text(ov, "C R Y S T A L   D E F E N S E", (WIDTH // 2, 204), 30, UI_CYAN,
                      anchor="midtop", bold=True)
            draw_text(ov, "An isometric spritesheet + HUD prototype", (WIDTH // 2, 240), 22,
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
            draw_text(ov, "Mine crystals, raise towers and keep the camp core alive for %d waves." % WAVES_TO_WIN,
                      (WIDTH // 2, 622), 19, (206, 218, 244), anchor="midtop")
            blink = int(170 + 85 * abs(math.sin(self.time * 2.6)))
            draw_text(ov, "PRESS ENTER OR CLICK TO PLAY", (WIDTH // 2, 692), 30, UI_AMBER,
                      anchor="midtop", bold=True, alpha=blink)
            draw_text(ov, "Icons · FX · UI · font: Kenney (kenney.nl, CC0)   ·   atlas: assets/spritesheet_annotated.png",
                      (WIDTH // 2, 752), 17, (150, 164, 198), anchor="midtop")

        elif state == "paused":
            pygame.draw.rect(ov, (8, 10, 22, 176), (0, 0, WIDTH, HEIGHT))
            draw_text(ov, "PAUSED", (WIDTH // 2, 168), 112, UI_TEXT, anchor="midtop", bold=True,
                      shadow=(6, 8, 16))
            draw_text(ov, "P or ESC: resume     ·     R: restart     ·     right-click: cancel tool",
                      (WIDTH // 2, 300), 21, (200, 212, 240), anchor="midtop")
            self._controls_card(ov, pygame.Rect(WIDTH // 2 - 380, 370, 760, 176), title="CONTROLS")
            draw_text(ov, "Wave %d  ·  %d crystals  ·  Camp core %d/%d" % (
                g.wave, g.crystals, g.core_hp, g.core_max),
                (WIDTH // 2, 586), 21, UI_AMBER, anchor="midtop", bold=True)

        elif state in ("victory", "gameover"):
            won = state == "victory"
            if won:
                pygame.draw.rect(ov, (16, 12, 6, 172), (0, 0, WIDTH, HEIGHT))
                title, col = "ISLAND DEFENDED!", UI_GOLD
                sub = "The camp core survived all %d waves." % WAVES_TO_WIN
            else:
                pygame.draw.rect(ov, (22, 8, 14, 176), (0, 0, WIDTH, HEIGHT))
                title, col = "THE CAMP FELL", UI_RED
                sub = "The slimes overran the island on wave %d." % max(1, g.wave)
            draw_text(ov, title, (WIDTH // 2 + 4, 116 + 5), 98, (8, 10, 20), anchor="midtop", bold=True)
            draw_text(ov, title, (WIDTH // 2, 116), 98, col, anchor="midtop", bold=True)
            draw_text(ov, sub, (WIDTH // 2, 214), 24, (214, 224, 246), anchor="midtop")

            rect = pygame.Rect(WIDTH // 2 - 250, 280, 500, 218)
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
            blink = int(170 + 85 * abs(math.sin(self.time * 2.6)))
            if won:
                prompt = "ENTER: endless waves      R: new game"
            else:
                prompt = "ENTER or CLICK: try again      R: new game"
            draw_text(ov, prompt, (WIDTH // 2, 560), 28, UI_AMBER, anchor="midtop", bold=True, alpha=blink)
