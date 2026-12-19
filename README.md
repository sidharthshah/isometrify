# ISOMETRIFY — Crystal Defense

A small, complete isometric game in Pygame built to answer two questions:

1. **What should the spritesheet look like?** → a 12 × 8 grid of 64×64 cells with one anchor convention, exported as PNG + JSON + an annotated designer sheet.
2. **How should the HUD work?** → a modular HUD with core health, wave tracker, crystal wallet, minimap, toasts, hotbar, context card, tooltips and overlays.

You are a tiny prospector on a floating island. Mine crystal nodes, spend the shards on
Arrow Spires, Frost Crystals and Ember Mortars, and keep the campfire core alive through
8 waves of slimes (then endless mode if you are feeling brave).

**Every run rolls a brand-new procedurally generated island** — coastline shape, rotation,
ponds, biomes, landmark, portal bearings, paths, crystal-node layout and prop scatter all
change. Launch again (or press `R` / start a new game) and you get a different map.

---

## Screenshots

Captured at 1280 × 800 with the bundled high-resolution atlas
(`python3 main.py --sheet assets/spritesheet_new.png`); the built-in procedural atlas is shown
in [What the spritesheet looks like](#what-the-spritesheet-looks-like).

<table>
  <tr>
    <td width="50%" valign="top"><img src="screenshots/01_title.png" alt="Title screen" width="100%"><br><sub><b>Title screen</b> — sprite line-up, how-to-play card and Campaign / Blitz mode buttons</sub></td>
    <td width="50%" valign="top"><img src="screenshots/12_campaign_select.png" alt="Campaign level select" width="100%"><br><sub><b>Campaign select (Easy)</b> — 24 handcrafted levels across Easy, Medium & Hard with saved stars</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="screenshots/13_campaign_hard.png" alt="Campaign Hard levels" width="100%"><br><sub><b>Campaign select (Hard)</b> — up to 5 portals, 12 brutal waves and twin Slime Kings</sub></td>
    <td width="50%" valign="top"><img src="screenshots/14_blitz_select.png" alt="Blitz mode select" width="100%"><br><sub><b>Blitz mode</b> — countdown survival presets: Easy (3:00), Medium (5:00) & Hard (7:00)</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="screenshots/15_blitz_combat.png" alt="Blitz combat" width="100%"><br><sub><b>Blitz combat</b> — non-stop escalating spawns, threat tiers, passive crystal trickle and countdown clock</sub></td>
    <td width="50%" valign="top"><img src="screenshots/16_phase2_3_showcase.png" alt="Phase 2 and 3 showcase" width="100%"><br><sub><b>Active play & new content</b> — 8-slot hotbar, Arc Spire lightning, Crystal Drill, Stone Wall, buff aura, Dash pill, zoom and new slimes</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="screenshots/02_mining.png" alt="Mining a crystal node" width="100%"><br><sub><b>Mining</b> — hold SPACE / LMB near a highlighted crystal node to collect shards</sub></td>
    <td width="50%" valign="top"><img src="screenshots/03_towers_built.png" alt="Towers built" width="100%"><br><sub><b>Defences up</b> — depleted crystal nodes, freshly built towers and toast notifications</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="screenshots/08_build_preview.png" alt="Build preview ghost" width="100%"><br><sub><b>Build preview</b> — ghost sprite, valid-tile highlight, range ring and hotbar tooltip</sub></td>
    <td width="50%" valign="top"><img src="screenshots/09_tower_card_tooltip.png" alt="Tower inspection card" width="100%"><br><sub><b>Tower card</b> — selected Arrow Spire: level pips, stats, HP, Upgrade / Sell buttons</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="screenshots/04_wave03_combat.png" alt="Wave 3 combat" width="100%"><br><sub><b>Wave 3</b> — Swift Slimes join the fray, with the wave banner and frost pulses</sub></td>
    <td width="50%" valign="top"><img src="screenshots/05_wave06_combat.png" alt="Wave 6 combat" width="100%"><br><sub><b>Wave 6</b> — Rock Brutes, arrows, frost rings and Ember Mortar splash damage</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="screenshots/06_boss_fight.png" alt="Slime King boss fight" width="100%"><br><sub><b>Boss fight</b> — the Slime King arrives with a dedicated boss bar and boss music</sub></td>
    <td width="50%" valign="top"><img src="screenshots/07_victory.png" alt="Victory screen" width="100%"><br><sub><b>Victory</b> — earned stars, level stats, Next Level / Endless / Campaign / Retry buttons</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="screenshots/10_paused.png" alt="Pause screen" width="100%"><br><sub><b>Pause</b> — Resume, Restart, Campaign / Blitz and Main Menu buttons; music ducks</sub></td>
    <td width="50%" valign="top"><img src="screenshots/11_island_variety.png" alt="Island variety" width="100%"><br><sub><b>Island variety</b> — classic, oval, lobed, clover and satellite-islet archetypes</sub></td>
  </tr>
</table>

---

## Run it

```bash
pip install -r requirements.txt   # pygame-ce (the original pygame 2.x also works)
python3 main.py                  # new procedural island on every launch / restart
python3 main.py --seed 123       # replay one specific island (for testing / sharing)
python3 main.py --sheet assets/spritesheet_new.png   # use the high-res custom atlas
```

**Procedural islands, every run.** With no `--seed`, each launch (and every restart or
"new game") picks a fresh random seed and generates a different island — shape archetype,
coastline, ponds, biomes, landmark, portal bearings, carved paths, crystal-node layout and
props. `--seed N` pins the whole simulation (island + waves + particles) for a reproducible run.

World art is drawn procedurally at boot (≈50 ms) in a flat, outline-free style that matches
Kenney's UI/icons, and exported to `assets/`. The HUD chrome, font, cursors, HUD icons, FX
sprites and foley SFX use **Kenney's CC0 asset packs**, vendored under `assets/kenney/` and
`assets/audio/`. Original background music and synthesized effects live in `assets/audio/` too.
If those folders or the audio device are missing the game still runs (silently) on procedural
fallbacks.

| Flag | What it does |
| --- | --- |
| `--seed N` | pin a specific seed (island shape, biomes, nodes, portals and waves all reproducible) |
| `--sheet PNG` | use a custom 12×8 spritesheet image at any resolution (e.g. `assets/spritesheet_new.png`) instead of the built-in atlas |
| `--use-png` | load `assets/spritesheet.png` + `spritesheet.json` instead of drawing sprites in code |
| `--no-assets` | skip exporting `assets/spritesheet*` at boot |

> Looking for CC0 art to extend the prototype? `assets/kenney/` holds the original Kenney
> source files (icons, particles, UI 9-slices, font, cursors) plus `LICENSES.md`.

---

## How to play

| Input | Action |
| --- | --- |
| `WASD` / Arrows | Move (2:1 isometric movement, slides along walls) |
| `Space` or hold `LMB` | Mine the highlighted crystal node when it is in reach |
| `1` – `5` | Pick Pickaxe / Arrow Spire / Frost Crystal / Ember Mortar / Repair Camp |
| `LMB` on a tile | Place the selected building (ghost preview shows validity + range) |
| `LMB` with Pickaxe on a tower | Select it → bottom-left card shows stats, Upgrade and Sell buttons |
| `U` / `X` | Upgrade / sell the selected tower |
| `Enter` | Call the next wave early (+5 crystals) or start the game |
| `P` / `Esc` | Pause (or cancel the current tool/selection) |
| `M` | Mute / unmute music and sound effects (any screen) |
| `RMB` | Cancel selection, back to the Pickaxe |
| `R` (pause / end screens) | Restart |

**Loop:** each crystal node has 4 shards × 5 crystals. Slimes spawn from the four purple
rune portals and walk a flow field to the camp core (100 HP). Towers block movement, so a
walled-off slime attacks the nearest tower instead. Clear wave 8 to win, then `Enter`
continues into endless waves.

| Tower | Build / Upgrade costs | Role |
| --- | --- | --- |
| **Arrow Spire** | 30 → 25 → 45 | fast single-target arrows (12 / 20 / 32 dmg) |
| **Frost Crystal** | 45 → 40 → 60 | rhythm pulse that damages and slows everything in range |
| **Ember Mortar** | 70 → 55 → 70 | lobbed firebomb, heavy splash damage |

Enemies: Green Slime (basic), Swift Slime (fast, wave 3+), Rock Brute (tanky, wave 5+),
Slime King (boss, wave 8). Repair Camp heals 30 HP for 20 crystals.

---

## Audio

**Background music** — three original seamless loops synthesized from scratch with numpy
(no samples), rendered into circular buffers so tails wrap around the loop point without a click:

| Track | Length | Vibe | When it plays |
| --- | --- | --- | --- |
| `music_title.ogg` | 32.7 s, 88 BPM | calm music-box arpeggio + soft pad | title screen |
| `music_gameplay.ogg` | 56.5 s, 102 BPM | cozy marimba plucks, warm bass, light shaker & rim, gentle lead | all normal waves |
| `music_boss.ogg` | 31.0 s, 124 BPM | driving bass ostinato, off-beat stabs, urgent lead, four-on-the-floor | switches in automatically while the Slime King is alive, back to gameplay when it dies |

Music follows game state (`game._sync_music()`): title → gameplay → boss → stops for the
victory / game-over stinger, fades between tracks, ducks to ~45 % volume while paused, and
resumes where it left off. `M` toggles master mute (music volume 0 + active SFX channels stopped).

**Sound effects** — 26 logical cues / 36 files in `assets/audio/sfx/`, with per-cue cooldowns and
random variants so rapid events never stack into noise:

| Event | Sound | Source |
| --- | --- | --- |
| Move | grass footsteps (5 variants) synced to the walk cycle | Kenney Impact Sounds |
| Mine hit / node depleted | pickaxe strikes (5 variants) + glass shatter | Kenney Impact Sounds |
| Build / upgrade / sell / repair | wood thunk, positive chimes, coin jingle | Kenney Impact + RPG Audio + Interface Sounds |
| Deny / error | short error blip | Kenney Interface Sounds |
| Hotbar, buttons, pause, cancel | UI click / switch | Kenney UI Pack |
| Arrow Spire / arrow impact | plucked bowstring (2 variants) + light hit | Kenney Interface Sounds + Impact Sounds |
| Frost Crystal pulse | shimmering chime sweep | synthesized |
| Mortar launch / blast | low thump → noise + sub-bass explosion | synthesized |
| Slimes | spawn blip, squishy death bloop (2 variants) | synthesized |
| Waves & boss | horn stinger, clear arpeggio, low growl, boss-slain sweep | synthesized |
| Core hit / tower hit / tower down | heavy punch, metal clank, collapse | Kenney Impact Sounds |
| Victory / game over | short major fanfare / descending minor motif | synthesized |

Regenerating original audio is optional and only needed if you tweak `tools/generate_audio.py`:

```bash
python3 tools/generate_audio.py     # needs numpy + ffmpeg; writes OGG into assets/audio/
```

`audio.py` degrades gracefully: if the mixer cannot open an audio device or `assets/audio/` is
missing, every play call becomes a no-op and the game runs silently. Sources, licenses and the
Kenney mapping are listed in [`assets/audio/LICENSES.md`](assets/audio/LICENSES.md).

---

## What the spritesheet looks like

![annotated spritesheet](assets/spritesheet_annotated.png)

*This annotated designer sheet shows the built-in procedural atlas (the default when running
`python3 main.py` without flags). The gallery at the top was captured with the bundled
high-resolution redraw `assets/spritesheet_new.png` via `--sheet`.*

The atlas is the single source of truth for **world art and HUD icons**. World cells are drawn
in a **flat "Kenney-style"** look: bright fills, 2-tone light/dark facets, round-capped strokes
and no dark outlines, so they sit naturally next to Kenney's solid glyph icons, UI skins and
Mini Square font. It is a plain
`12 × 8` grid of `64 × 64` cells (768 × 512 px) exported three ways:

| File | Purpose |
| --- | --- |
| `assets/spritesheet.png` | raw transparent atlas used by the game |
| `assets/spritesheet.json` | frame rects, anchors, categories and animation groups |
| `assets/spritesheet_annotated.png` | labelled designer sheet (row/col tags, names, amber anchor crosses) |

### Geometry & the one anchor rule

* Isometric tiles are **64 × 32** diamonds, drawn in a cell centred on `(32, 48)`.
* Every upright sprite (props, player, slimes, buildings) puts its **feet / ground contact
  point on that same `(32, 48)`**.
* Icons, projectiles and effects are **centre-anchored on `(32, 32)`**.

That gives the renderer a single line of math:

```python
iso = ((gx - gy) * 32, (gx + gy) * 16)          # tile coords -> world pixels
screen.blit(frame, (iso_x - anchor_x, iso_y - anchor_y))
```

Objects are then painter-sorted by `gx + gy`, which is why a tall pine in front of the
player correctly overlaps them.

### Cell map

| Row | Category | Columns (0 → 11) |
| --- | --- | --- |
| 0 | **Terrain tiles** (64×32 diamonds) | grass_a, grass_b, grass_flowers, path, sand, stone, moss, water_0, water_1, water_2, waste (portal rune), cobble |
| 1 | **Nature props** | pine, tree, bush, boulder, crystal_4, crystal_3, crystal_2, crystal_1, stump, decal_rocks, decal_flowers, decal_grass |
| 2 | **Player SW → SE** | SW walk 0-3, SW mine 0-1, SE walk 0-3, SE mine 0-1 |
| 3 | **Player NW → NE** | NW walk 0-3, NW mine 0-1, NE walk 0-3, NE mine 0-1 |
| 4 | **Slimes** | green 0-3, purple 0-3, brute 0-3 (4-frame squash/hop cycle) |
| 5 | **Boss + effects** | king 0-3, explosion 0-3, frost pulse 0-3 |
| 6 | **Icons + projectiles** | proj_arrow, proj_mortar, icon_crystal, icon_pickaxe, icon_spire, icon_frost, icon_mortar, icon_repair, icon_flame, icon_skull, icon_coin, icon_upgrade |
| 7 | **Buildings** | camp, spire 1-3, frost 1-3, mortar 1-3, rubble, camp_out |

Notes on the design:

* **Crystal nodes are 4 mining stages** (`prop_crystal_4` … `prop_crystal_1`) so the world
  visibly cracks as it is mined; the node disappears when depleted.
* **Player has 6 frames per facing**: a 4-frame walk and a 2-frame pickaxe swing
  (wind-up / impact). In-game the swing timing is synced to the 0.36 s hit tick.
* **HUD icons live in the same atlas** (`icon_*`, `proj_*`) so the hotbar, wallet, buttons,
  toasts and tooltips all share one asset pipeline and one art style. Eight of the ten icons
  (crystal, spire, mortar, repair, flame, skull, coin, upgrade) are **Kenney Board Game Icons /
  Game Icons** glyphs re-tinted with the game palette and given a soft glow + drop shadow;
  `icon_pickaxe` and `icon_frost` are flat single-colour glyphs drawn in code and composed with
  the exact same glow/shadow recipe (Kenney's icon packs have no pickaxe or snowflake). All ten
  therefore read as one icon family. `proj_arrow` / `proj_mortar` remain flat world sprites.
* **FX row 5 is Kenney Particle Pack art**: `fx_explosion_0..3` layers `fire_01/02`, `smoke_02/03/04/06/08`,
  `flare_01`, `star_05/07`, and `fx_frost_0..3` squashes the `magic_02/03/05` rune/star shapes 2:1
  onto the iso ground plane — all re-coloured and composed at build time. If the particle files
  are absent, the original procedural explosion/frost rings are drawn instead.
* **Animation groups** are listed in JSON, e.g. `slime_green: [slime_green_0..3]`,
  `player_sw_mine: [player_sw_mine0, player_sw_mine1]`, `tile_water: [tile_water_0..2]`.

### JSON shape

```json
{
  "meta": { "cell": 64, "cols": 12, "rows": 8, "tile": {"w": 64, "h": 32},
            "anchors": {"tile": [32, 48], "upright": [32, 48], "centre": [32, 32]} },
  "frames": {
    "player_sw_walk0": {"row": 2, "col": 0, "rect": [0, 128, 64, 64],
                        "anchor": [32, 48], "category": "player"}
  },
  "animations": { "slime_green": ["slime_green_0", "slime_green_1", "slime_green_2", "slime_green_3"] }
}
```

### Swapping in real art

The game only asks the sheet for frames **by name**, using the anchors above. There are two
ways to drop in custom art (a repaint, a higher-resolution redraw, or a completely new set):

**1. One-off / experiment — `--sheet` (recommended)**

```bash
python3 main.py --sheet assets/spritesheet_new.png
```

* The PNG can be **any resolution** as long as it keeps the 12 × 8 layout (e.g. the bundled
  `assets/spritesheet_new.png` is 2496 × 1664 with 208 px cells — 3.25× the 64 px cells).
  It is rescaled to the 768 × 512 reference and sliced into the usual 64 × 64 frames at
  boot, so all anchors and draw code stay identical.
* A `*.json` with the same basename as the PNG (e.g. `spritesheet_new.json`) is used for
  frame rects if present; otherwise the fixed `LAYOUT` row/column order is assumed.
* On success the console prints `[isometrify] using custom spritesheet: …`; on a missing or
  invalid file it prints a warning and falls back to the built-in atlas.
* `--sheet` also covers HUD icons (`icon_*`), FX (`fx_*`), projectiles and buildings because
  they all live in the same atlas. When a custom sheet is loaded the boot-time atlas export
  is skipped, so `assets/spritesheet.png` is **not** overwritten.

**2. Permanent replacement — `--use-png`**

Replace `assets/spritesheet.png` with your own image (keep `spritesheet.json` alongside it;
the exported JSON already describes the 12 × 8 layout, and high-res PNGs are normalised the
same way) and launch:

```bash
python3 main.py --use-png
```

> Note: a plain `python3 main.py` run re-exports the built-in procedural atlas over
> `assets/spritesheet.png` at boot, so always pass `--use-png` (or `--sheet PATH`) when you
> want custom art. Passing `--no-assets` stops the export but still draws the *built-in*
> art unless combined with `--use-png` / `--sheet`.

The smoke test includes a pixel-exact PNG round-trip check, so the exported atlas + JSON
are guaranteed to be a real, sufficient asset (not just a preview). To iterate on the built-in
procedural art instead, edit the drawing functions in `spritesheet.py` and re-run the game.

---

## How the HUD works

![tower card and tooltip](screenshots/09_tower_card_tooltip.png)

Everything is drawn onto one reusable `SRCALPHA` overlay per frame (`hud.py`). `ui.py` provides
Kenney **UI Pack** 9-sliced panels/buttons (tinted navy for panels, green for Upgrade, yellow for
Sell, grey-navy for disabled), the **Kenney Mini Square** font, cached text and sprite scaling,
custom Kenney **Cursor Pack** cursors (arrow in the world, hand over clickable HUD elements) and
procedural fallbacks if `assets/kenney/` is missing. The HUD is a fixed 1280 × 800 layout with
clear ownership for each corner:

```
┌───────────────────────────┐   ┌──────────────────────────────┐   ┌──────────────────┐
│ CAMP CORE      100 / 100  │   │ WAVE 5 / 8         14 LEFT   │   │ CRYSTALS   120   │
│  [flame] [██████████░░░░] │   │  [██████░░░░░░░]             │   └──────────────────┘
└───────────────────────────┘   │  flavour / hint line         │   ┌──────────────────┐
                                └──────────────────────────────┘   │ ISLAND MAP 34x34 │
                                ┌──────────────────────────────┐   │  tiles + markers │
                                │ SLIME KING [███████░░░] boss │   │  + view frustum  │
                                └──────────────────────────────┘   └──────────────────┘
                                                                   ┌ toasts (4 max) ──┐
┌───────────────────────────┐                                      └──────────────────┘
│ PROSPECTOR'S GUIDE       │
│  or SELECTED TOWER card   │              ┌──────────────────────────────────────────┐
│  [UPGRADE 25 U][SELL 15 X]│              │ [1 pick] [2 spire] [3 frost] [4 mortar] [5 repair] │
└───────────────────────────┘              └──────────────────────────────────────────┘
```

| Element | Details |
| --- | --- |
| **Camp core** (top-left) | flame icon in an amber ring, label, `hp / max`, rounded bar that shifts green → amber → red; panel border flashes red on hits |
| **Wave tracker** (top-centre) | during build phase: countdown, progress ring/bar and *"ENTER: call wave early (+5 crystals)"* — the panel is also clickable to call early. During combat: `WAVE n / 8`, remaining count, clear-progress bar. Boss bar appears underneath when the Slime King is alive |
| **Crystal wallet** (top-right) | crystal icon + number; the icon bumps when crystals are gained, and the whole panel flashes red when a purchase fails |
| **Minimap** (below wallet) | 168 × 168 top-down map of the 34 × 34 world: terrain colours, purple portals, cyan crystal nodes, tower dots by type, amber core, red slime dots, white player dot, plus the white camera frustum parallelogram |
| **Toasts** (below minimap) | newest first, max 4, slide in from the right, fade out, optional atlas icon, colour-coded (cyan build, green upgrade/repair, red errors, amber info) |
| **Hotbar** (bottom-centre) | 5 slots (66 px) built on Kenney square-button skins: atlas icon, key badge top-left, crystal cost chip bottom-right (red + dimmed icon + darker slot when unaffordable, "TOOL" chip for the pickaxe). Selected slot lifts 4 px with a blue gradient skin + amber outline and glow; hover uses the lighter gradient skin. Hovering shows a rich tooltip above the bar with stats and upgrade costs |
| **Context card** (bottom-left) | default: compact controls guide. When a tower is selected: name + level pips, live stats, HP bar, next-level preview, and two clickable Kenney buttons — green **UPGRADE** (crystal cost) and yellow **SELL** (coin refund) with dark text/icons on bright skin and hotkeys `U` / `X`; disabled/maxed buttons use a muted navy skin |
| **World tooltips** | hovering a crystal node with the Pickaxe explains shards left / how to mine; hovering a tower offers inspection |
| **World-space feedback** | hover tile diamond (green = valid, amber = valid but unaffordable, red = blocked, cyan = node in reach), build ghost + range ring, tower range ring when selected, mining progress bar, per-entity HP bars, boss bar, floating `+5` / `-4` / `LV 2` texts, particle bursts, screen shake |
| **Banners** | large two-line centre banner ("WAVE 5 — Rock brutes smash in!", "SLIME KING", "WAVE CLEARED") with pop-in/fade |
| **Overlays** | title (lineup of atlas sprites, how-to-play card), pause (HUD stays visible dimmed behind), victory (stats + endless/new game), game over (stats + retry). All dim/blur via the same overlay pass |

Input is routed through the HUD's layout first (slot rects, buttons, panel rects via
`HUD.mouse_over_ui`), so clicks never fall through to the world behind a panel.

---

## Project layout

```
main.py             entry point, CLI flags, window/icon, fixed-step loop
settings.py         resolution, atlas geometry, balance tables (towers, enemies, waves), UI palette
spritesheet.py      procedural art + atlas builder + PNG/JSON/annotated exports + custom-sheet loader
world.py            procedural island generator (archetypes, ponds, biomes, landmarks, portals,
                    carved paths, node layouts, scatter), tiles, flow field, collision
entities.py         Player, Enemy, Tower, Arrow, MortarShell, Effect, Particle, FloatText
game.py             state machine, input, camera, waves, selection, rendering, juice, music state sync
audio.py            music/sfx manager: loops, per-cue cooldowns, variants, mute, pause ducking, graceful fallback
hud.py              HUD layout, drawing, overlays, toasts, banners, tooltips
ui.py               Kenney UI 9-slice skin, font (cached), text, panels/buttons, bars, sprites, iso highlights
assets/             generated atlas PNG/JSON/annotated sheet
assets/spritesheet_new.png  optional high-resolution (2496×1664, 208px cells) redraw of the same
                    12×8 atlas, auto-normalised to 64px frames when passed to --sheet
assets/kenney/      vendored Kenney CC0 source assets + LICENSES.md (font, icons, particles, UI skins, cursors)
assets/audio/       original music + synth SFX + Kenney CC0 foley (33 OGG files) + LICENSES.md
screenshots/        captures produced by the smoke test
tools/smoke_test.py headless bot playthrough + unit-ish checks + optional screenshots
tools/generate_audio.py  numpy/ffmpeg synth script that renders the music + synthesized SFX
tools/make_variety_sheet.py  renders screenshots/11_island_variety.png (one seed per archetype)
```

### Procedural world generation

![island variety](screenshots/11_island_variety.png)

Each run generates a 34 × 34 tile island from scratch (≈3–4 ms per world):

* **Shape archetypes** — `classic`, `oval` (stretched + randomly rotated), `lobed` (bays and
  peninsulas), `clover` (three big lobes) and `islets` (a slightly smaller main island ringed by
  2–4 decorative satellite islets). Every shape adds random harmonic coastline detail and a
  variable beach width.
* **Water** — shoreline sand, plus 0–2 smooth inland ponds with their own sand rims when the
  map roll allows. Stray land fragments are trimmed so the main island stays connected.
* **Biomes** — two smooth random wave-noise fields carve coherent forest floor (`moss`,
  ~17–27% of grass) and rocky highlands (`stone`, ~9–16%) with ragged organic edges.
* **Landmark** — one of a flower **meadow** (flower turf + decals), a dense **grove** (heavy tree
  cluster), a **stone circle** (ring of stone tiles with boulders and flowers inside), or none.
* **Slime portals** — 4 portals placed near the coast at a random rotated bearing
  (0°, 90°, 180°, 270° + jitter), never too close to the core or each other. A 3 × 3 cobbled
  camp plaza is laid around the core and a BFS-carved path (random checker / dirt / cobble
  style) is cut through the land from the core to every portal.
* **Crystal nodes** — 8 nodes in one of three layouts: `spread` (evenly spaced), `clusters`
  (2–3 crystal outcrops) or `ring` (a band around the mid-radius). Nodes are never orthogonally
  adjacent, keep a free ring of tiles, and are verified to be mineable from walkable ground.
* **Scatter** — trees, bushes, boulders and decals are weighted by biome, noise-driven forest
  density and landmark, so forests clump naturally and paths/portals/plaza stay clear. Grass
  tiles get random variants and the meadow leans into flower tiles.
* **Robustness** — after building it validates 4 portals, 8 reachable crystal nodes and ≥22
  buildable tiles around the core, retrying with a new shape if needed (in practice every seed
  succeeds on the first attempt: a 500-seed sweep produced 500 distinct valid maps, 0 failures).
  Portal connectivity is guaranteed by the BFS-carved land paths, and the core area is always
  kept as clear green/path ground for building.
* **Enemy AI** — a BFS flow field from the core (recomputed whenever a building or node
  changes the solid map). If buildings completely wall off the core, slimes fall back to the
  nearest tower: they BFS-route around trees and water to reach it, attack until it is
  destroyed, then rejoin the flow field toward the core.
* **Determinism** — the seed (random per launch unless `--seed N` is passed) determines the
  whole run: island, nodes, portals, prop scatter, particles and wave spawn jitter.
* **Calm ocean animation** — all sea tiles share one slow, globally in-sync crossfade through
  the 3 water frames (24 s per cycle, 8 blend slices; static mirrored tiles for variety) instead
  of per-tile frame flipping. Tune `WATER_ANIM_CYCLE` / `WATER_ANIM_STEPS` in `settings.py`, or
  set `WATER_ANIM_CYCLE = 0.0` for completely still water.

---

## Checks & tools

```bash
python3 tools/smoke_test.py                  # headless full-loop verification
python3 tools/smoke_test.py --shots shots    # also write screenshots
python3 tools/smoke_test.py --seed 7         # try another island

# regenerate the README gallery / variety sheet with the bundled high-res atlas:
python3 tools/smoke_test.py --shots screenshots --sheet assets/spritesheet_new.png
python3 tools/make_variety_sheet.py --sheet assets/spritesheet_new.png
```

The smoke test (no display needed, uses `SDL_VIDEODRIVER=dummy`) checks:

1. **Atlas round-trip** — exported PNG + JSON reproduce the procedural frames pixel-for-pixel;
   if `assets/spritesheet_new.png` is present it is also loaded and checked (96 frames, 64×64).
2. **World generation** — 4 reachable portals, 8 reachable/approachable crystal nodes,
   buildable space around the core, valid spawn; two different seeds give different islands.
3. **Blockade fallback** — walling the core in with towers makes a slime path around obstacles
   and attack a tower.
4. **Audio** — all three music tracks and 26 SFX cues load under the dummy audio driver; title →
   gameplay → boss → stop-on-gameover music switching, pause ducking, mute toggling and every
   SFX hook run without errors.
5. **Bot playthrough** — a bot using real key/mouse events mines nodes, builds and upgrades
   towers, wins the 8-wave campaign, and continues into endless mode.

---

## Credits & licenses

* **Code, flat world art, game design** — this prototype. Terrain, props, player, slimes, towers,
  crystal nodes, projectiles and `icon_pickaxe` / `icon_frost` are generated procedurally in
  `spritesheet.py` using a flat, outline-free style and palette chosen to match Kenney's UI/assets.
  Kenney does not publish a 2D isometric terrain/character set, so those cells are original art.
* **Original audio (CC0 1.0, this project)** — background music loops (`music_title`, `music_gameplay`,
  `music_boss`) and the synthesized effects (explosion, frost pulse, slime squishes, spawn blip,
  mortar launch, wave horn/clear, boss roar/slain, victory & game-over jingles), all generated by
  `tools/generate_audio.py` from pure numpy synthesis. Details in
  [`assets/audio/LICENSES.md`](assets/audio/LICENSES.md).
* **Kenney (kenney.nl)** — CC0 1.0 (public domain dedication), no attribution required, credited with thanks:
  * [Kenney Fonts](https://kenney.nl/assets/kenney-fonts) — *Kenney Mini Square* (all UI text)
  * [Board Game Icons](https://kenney.nl/assets/board-game-icons) — crystal, spire, mortar, repair, flame, skull, coin icons
  * [Game Icons](https://kenney.nl/assets/game-icons) — upgrade arrow
  * [Particle Pack](https://kenney.nl/assets/particle-pack) — explosion and frost pulse FX cells, icon glow halo
  * [UI Pack](https://kenney.nl/assets/ui-pack) — 9-sliced panels, cards, buttons and hotbar slot frames + click/switch sounds
  * [Cursor Pack](https://kenney.nl/assets/cursor-pack) — pointer and hand cursors
  * [Impact Sounds](https://kenney.nl/assets/impact-sounds) — footsteps, pickaxe hits, glass shatter, metal clanks, punch
  * [Interface Sounds](https://kenney.nl/assets/interface-sounds) — confirm/repair chimes, error blip, bowstring plucks
  * [RPG Audio](https://kenney.nl/assets/rpg-audio) — coin jingle for selling towers

  Exact files, source URLs and the modifications we made are listed in
  [`assets/kenney/LICENSES.md`](assets/kenney/LICENSES.md) and
  [`assets/audio/LICENSES.md`](assets/audio/LICENSES.md); the original `License.txt` files ship
  alongside each pack.

## Ideas for the next iteration

* Add optional island "modifiers" (e.g. night island, double ponds, wealthy crystal fields) or a seed picker on the title screen so players can share maps.
* Swap/extend world cells with your own art using `--sheet PNG` and the annotated sheet as a guide.
* Add a small in-game audio settings panel (music/SFX volume sliders, track preview) and remember settings between runs.
* Use more of the vendored Kenney Particle Pack for in-world hit sparks, mining chips and mortar muzzle flashes (the current particles are flat circles).
* Add a second gameplay music variant with layers that build in as waves get harder.
* Multi-tile buildings, more tower archetypes (chain lightning, walls), and enemy variety (flying/ranged slimes).
* Mouse-wheel zoom / drag-pan camera, and click-to-ping on the minimap.
* Wave preview panel showing the next wave's composition before calling it early.
