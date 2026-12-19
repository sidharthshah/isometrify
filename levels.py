"""24-level campaign definitions across Easy, Medium, and Hard difficulties.

Each level specifies a unique island seed, shape archetype, landmark, node
layout, portal count, wave count, resource tuning, enemy multipliers, and a
wave-composition style so every island feels distinct to play.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

from settings import UI_GREEN, UI_AMBER, UI_RED

DIFFICULTIES = ("easy", "medium", "hard")

MODE_CAMPAIGN = "campaign"
MODE_BLITZ = "blitz"

DIFFICULTY_META = {
    "easy": {"label": "EASY", "short": "EASY", "color": UI_GREEN, "tint": (44, 120, 68)},
    "medium": {"label": "MEDIUM", "short": "MED", "color": UI_AMBER, "tint": (150, 108, 36)},
    "hard": {"label": "HARD", "short": "HARD", "color": UI_RED, "tint": (146, 52, 62)},
}

SAVE_FILENAME = "save_progress.json"


@dataclass(frozen=True)
class LevelDef:
    id: int
    name: str
    difficulty: str          # "easy" | "medium" | "hard"
    seed: int
    archetype: str           # "classic" | "oval" | "lobed" | "clover" | "islets"
    landmark: str            # "meadow" | "grove" | "stone_circle" | "none"
    node_layout: str         # "spread" | "clusters" | "ring"
    portal_count: int        # 2..5
    node_count: int          # 6..10
    pond_chance: float       # 0.0 or 1.0
    waves: int
    start_crystals: int
    core_hp: int
    first_build_time: float
    build_time: float
    enemy_hp_mult: float
    enemy_speed_mult: float
    wave_style: str          # "intro" | "balanced" | "swift" | "brute" | "swarm" | "boss_rush"
    desc: str


# ----------------------------------------------------------------------------
# 24 handcrafted levels: 8 Easy, 8 Medium, 8 Hard
# ----------------------------------------------------------------------------
LEVELS: tuple[LevelDef, ...] = (
    # ============================ EASY (1 - 8) ==============================
    LevelDef(
        id=1, name="Sunny Meadow", difficulty="easy", seed=1001,
        archetype="classic", landmark="meadow", node_layout="spread",
        portal_count=2, node_count=9, pond_chance=0.0,
        waves=5, start_crystals=65, core_hp=120,
        first_build_time=24.0, build_time=12.0,
        enemy_hp_mult=0.78, enemy_speed_mult=0.92, wave_style="intro",
        desc="A calm meadow with only two portals and generous crystals.",
    ),
    LevelDef(
        id=2, name="Whispering Grove", difficulty="easy", seed=1002,
        archetype="oval", landmark="grove", node_layout="spread",
        portal_count=2, node_count=9, pond_chance=0.0,
        waves=5, start_crystals=60, core_hp=120,
        first_build_time=22.0, build_time=11.0,
        enemy_hp_mult=0.82, enemy_speed_mult=0.94, wave_style="intro",
        desc="Shaded pines surround a quiet clearing. Learn tower placement.",
    ),
    LevelDef(
        id=3, name="Pebble Cove", difficulty="easy", seed=1003,
        archetype="lobed", landmark="meadow", node_layout="clusters",
        portal_count=3, node_count=9, pond_chance=1.0,
        waves=6, start_crystals=60, core_hp=115,
        first_build_time=22.0, build_time=11.0,
        enemy_hp_mult=0.86, enemy_speed_mult=0.95, wave_style="balanced",
        desc="Three portals open along gentle bays. Cluster mining pays off.",
    ),
    LevelDef(
        id=4, name="Breeze Islets", difficulty="easy", seed=1004,
        archetype="islets", landmark="none", node_layout="ring",
        portal_count=3, node_count=10, pond_chance=0.0,
        waves=6, start_crystals=55, core_hp=115,
        first_build_time=20.0, build_time=11.0,
        enemy_hp_mult=0.88, enemy_speed_mult=0.96, wave_style="swift",
        desc="Satellite islets drift nearby while Swift Slimes test your aim.",
    ),
    LevelDef(
        id=5, name="Clover Hollow", difficulty="easy", seed=1005,
        archetype="clover", landmark="meadow", node_layout="spread",
        portal_count=3, node_count=9, pond_chance=1.0,
        waves=6, start_crystals=55, core_hp=110,
        first_build_time=20.0, build_time=10.0,
        enemy_hp_mult=0.90, enemy_speed_mult=0.97, wave_style="balanced",
        desc="Three winding lobes funnel slimes toward your waiting spires.",
    ),
    LevelDef(
        id=6, name="Old Stone Ring", difficulty="easy", seed=1006,
        archetype="classic", landmark="stone_circle", node_layout="ring",
        portal_count=3, node_count=9, pond_chance=0.0,
        waves=7, start_crystals=55, core_hp=110,
        first_build_time=20.0, build_time=10.0,
        enemy_hp_mult=0.92, enemy_speed_mult=0.98, wave_style="brute",
        desc="Ancient stones mark the ground where Rock Brutes first appear.",
    ),
    LevelDef(
        id=7, name="Twin Ponds", difficulty="easy", seed=1007,
        archetype="oval", landmark="grove", node_layout="clusters",
        portal_count=4, node_count=9, pond_chance=1.0,
        waves=7, start_crystals=60, core_hp=110,
        first_build_time=20.0, build_time=10.0,
        enemy_hp_mult=0.95, enemy_speed_mult=0.98, wave_style="swarm",
        desc="Four portals awaken around wide ponds. Build Frost Crystals!",
    ),
    LevelDef(
        id=8, name="Dawn Sanctuary", difficulty="easy", seed=1008,
        archetype="classic", landmark="meadow", node_layout="spread",
        portal_count=4, node_count=10, pond_chance=0.0,
        waves=7, start_crystals=65, core_hp=115,
        first_build_time=20.0, build_time=10.0,
        enemy_hp_mult=0.96, enemy_speed_mult=1.00, wave_style="balanced",
        desc="Easy finale: your first full showdown with the Slime King.",
    ),

    # =========================== MEDIUM (9 - 16) ============================
    LevelDef(
        id=9, name="Emerald Crossing", difficulty="medium", seed=2009,
        archetype="classic", landmark="grove", node_layout="spread",
        portal_count=4, node_count=8, pond_chance=0.0,
        waves=8, start_crystals=45, core_hp=100,
        first_build_time=18.0, build_time=9.0,
        enemy_hp_mult=1.00, enemy_speed_mult=1.00, wave_style="balanced",
        desc="The classic balanced battle across four rune portals.",
    ),
    LevelDef(
        id=10, name="Driftwood Bay", difficulty="medium", seed=2010,
        archetype="lobed", landmark="none", node_layout="clusters",
        portal_count=4, node_count=8, pond_chance=1.0,
        waves=8, start_crystals=45, core_hp=100,
        first_build_time=18.0, build_time=9.0,
        enemy_hp_mult=1.04, enemy_speed_mult=1.02, wave_style="swarm",
        desc="Deep bays bring relentless waves of green and swift slimes.",
    ),
    LevelDef(
        id=11, name="Windy Ridge", difficulty="medium", seed=2011,
        archetype="oval", landmark="stone_circle", node_layout="ring",
        portal_count=4, node_count=8, pond_chance=0.0,
        waves=8, start_crystals=50, core_hp=100,
        first_build_time=17.0, build_time=9.0,
        enemy_hp_mult=1.05, enemy_speed_mult=1.05, wave_style="swift",
        desc="A narrow ridge built for speed. Slow them down with Frost!",
    ),
    LevelDef(
        id=12, name="Shamrock Reef", difficulty="medium", seed=2012,
        archetype="clover", landmark="grove", node_layout="clusters",
        portal_count=4, node_count=8, pond_chance=1.0,
        waves=8, start_crystals=45, core_hp=95,
        first_build_time=17.0, build_time=8.5,
        enemy_hp_mult=1.08, enemy_speed_mult=1.03, wave_style="brute",
        desc="Heavy Rock Brutes march across the clover paths.",
    ),
    LevelDef(
        id=13, name="Archipelago", difficulty="medium", seed=2013,
        archetype="islets", landmark="meadow", node_layout="ring",
        portal_count=4, node_count=8, pond_chance=1.0,
        waves=9, start_crystals=50, core_hp=95,
        first_build_time=17.0, build_time=8.5,
        enemy_hp_mult=1.10, enemy_speed_mult=1.04, wave_style="balanced",
        desc="Longer siege framed by drifting islets and winding beaches.",
    ),
    LevelDef(
        id=14, name="Mossy Bastion", difficulty="medium", seed=2014,
        archetype="classic", landmark="grove", node_layout="clusters",
        portal_count=4, node_count=7, pond_chance=1.0,
        waves=9, start_crystals=40, core_hp=95,
        first_build_time=16.0, build_time=8.0,
        enemy_hp_mult=1.14, enemy_speed_mult=1.04, wave_style="brute",
        desc="Scarcer crystal nodes force smart upgrades over sprawl.",
    ),
    LevelDef(
        id=15, name="Shattered Atoll", difficulty="medium", seed=2015,
        archetype="lobed", landmark="stone_circle", node_layout="spread",
        portal_count=4, node_count=8, pond_chance=1.0,
        waves=9, start_crystals=45, core_hp=90,
        first_build_time=16.0, build_time=8.0,
        enemy_hp_mult=1.16, enemy_speed_mult=1.06, wave_style="swarm",
        desc="Splash damage shines here as the slime tides thicken.",
    ),
    LevelDef(
        id=16, name="Twilight Keep", difficulty="medium", seed=2016,
        archetype="clover", landmark="stone_circle", node_layout="ring",
        portal_count=4, node_count=8, pond_chance=0.0,
        waves=10, start_crystals=55, core_hp=95,
        first_build_time=16.0, build_time=8.0,
        enemy_hp_mult=1.20, enemy_speed_mult=1.06, wave_style="boss_rush",
        desc="Medium finale: endure 10 waves crowned by the Slime King.",
    ),

    # ============================ HARD (17 - 24) ============================
    LevelDef(
        id=17, name="Iron Shoals", difficulty="hard", seed=3017,
        archetype="lobed", landmark="stone_circle", node_layout="spread",
        portal_count=4, node_count=7, pond_chance=1.0,
        waves=9, start_crystals=40, core_hp=85,
        first_build_time=15.0, build_time=7.5,
        enemy_hp_mult=1.28, enemy_speed_mult=1.08, wave_style="balanced",
        desc="Toughened slimes hit harder and faster. Plan every shard.",
    ),
    LevelDef(
        id=18, name="Tempest Oval", difficulty="hard", seed=3018,
        archetype="oval", landmark="none", node_layout="ring",
        portal_count=4, node_count=7, pond_chance=0.0,
        waves=9, start_crystals=40, core_hp=85,
        first_build_time=14.0, build_time=7.0,
        enemy_hp_mult=1.32, enemy_speed_mult=1.12, wave_style="swift",
        desc="Blistering Swift Slimes rush from every angle.",
    ),
    LevelDef(
        id=19, name="Crag of Giants", difficulty="hard", seed=3019,
        archetype="classic", landmark="stone_circle", node_layout="clusters",
        portal_count=4, node_count=7, pond_chance=1.0,
        waves=10, start_crystals=45, core_hp=85,
        first_build_time=14.0, build_time=7.0,
        enemy_hp_mult=1.38, enemy_speed_mult=1.08, wave_style="brute",
        desc="Relentless Rock Brutes demand upgraded Ember Mortars.",
    ),
    LevelDef(
        id=20, name="Fivefold Gate", difficulty="hard", seed=3020,
        archetype="classic", landmark="grove", node_layout="spread",
        portal_count=5, node_count=8, pond_chance=0.0,
        waves=10, start_crystals=50, core_hp=85,
        first_build_time=15.0, build_time=7.5,
        enemy_hp_mult=1.35, enemy_speed_mult=1.09, wave_style="swarm",
        desc="Five portals tear open around the island. Cover every flank!",
    ),
    LevelDef(
        id=21, name="Dread Archipelago", difficulty="hard", seed=3021,
        archetype="islets", landmark="stone_circle", node_layout="clusters",
        portal_count=5, node_count=7, pond_chance=1.0,
        waves=10, start_crystals=45, core_hp=80,
        first_build_time=14.0, build_time=7.0,
        enemy_hp_mult=1.42, enemy_speed_mult=1.10, wave_style="balanced",
        desc="Tight resources, five portals, and barely room to breathe.",
    ),
    LevelDef(
        id=22, name="Venom Clover", difficulty="hard", seed=3022,
        archetype="clover", landmark="grove", node_layout="ring",
        portal_count=5, node_count=7, pond_chance=1.0,
        waves=11, start_crystals=45, core_hp=80,
        first_build_time=14.0, build_time=6.5,
        enemy_hp_mult=1.46, enemy_speed_mult=1.12, wave_style="swift",
        desc="A marathon of rapid assaults across the clover lobes.",
    ),
    LevelDef(
        id=23, name="Slime Citadel", difficulty="hard", seed=3023,
        archetype="lobed", landmark="stone_circle", node_layout="clusters",
        portal_count=5, node_count=7, pond_chance=1.0,
        waves=11, start_crystals=50, core_hp=75,
        first_build_time=13.0, build_time=6.5,
        enemy_hp_mult=1.52, enemy_speed_mult=1.12, wave_style="boss_rush",
        desc="Twin kings stalk the final waves of this unforgiving bastion.",
    ),
    LevelDef(
        id=24, name="Obsidian Crown", difficulty="hard", seed=3024,
        archetype="islets", landmark="stone_circle", node_layout="spread",
        portal_count=5, node_count=8, pond_chance=1.0,
        waves=12, start_crystals=55, core_hp=75,
        first_build_time=13.0, build_time=6.0,
        enemy_hp_mult=1.60, enemy_speed_mult=1.14, wave_style="boss_rush",
        desc="The ultimate trial: 12 brutal waves and a royal slime legion.",
    ),
)

LEVEL_BY_ID = {lv.id: lv for lv in LEVELS}


def get_level(level_id: int) -> LevelDef:
    return LEVEL_BY_ID.get(level_id, LEVELS[0])


def levels_for_difficulty(difficulty: str) -> list[LevelDef]:
    return [lv for lv in LEVELS if lv.difficulty == difficulty]


def level_wave_recipe(level: LevelDef, wave: int):
    """Return (counts_dict, hp_mult, flavour_text) tuned for a level & wave."""
    total = level.waves
    style = level.wave_style
    is_final = (wave == total)
    is_endless = (wave > total)

    if is_endless:
        over = wave - total
        counts = {
            "green": 10 + wave,
            "purple": 8 + wave,
            "brute": 3 + wave // 2,
            "healer": 1 + over // 2,
            "armored": 2 + over // 2,
            "splitter": 1 + over // 3,
            "shield": 1 + over // 2,
            "warden": 1 + over // 3,
            "bomber": 1 + over // 3,
        }
        if over % 3 == 0:
            counts["king"] = 1 + over // 6
        if over % 5 == 0 and over > 0:
            counts["overlord"] = 1
        hp_mult = level.enemy_hp_mult * (1.0 + 0.09 * (total - 1)) * (1.30 ** over)
        return counts, hp_mult, "Endless wave %d - stay sharp!" % wave

    # Progress from 0.0 (wave 1) to 1.0 (final wave)
    prog = 0.0 if total <= 1 else (wave - 1) / float(total - 1)
    tier_scale = {"easy": 0.90, "medium": 1.05, "hard": 1.20}.get(level.difficulty, 1.0)

    if style == "intro":
        counts = {"green": int(round((5 + wave * 2.0) * tier_scale))}
        if wave >= 3:
            counts["purple"] = max(1, wave - 1)
        if is_final and total >= 6:
            counts["brute"] = 1
    elif style == "swift":
        counts = {
            "green": max(3, int(round((4 + wave * 1.1) * tier_scale))),
            "purple": int(round((2 + wave * 1.9) * tier_scale)),
        }
        if wave >= 4:
            counts["brute"] = max(1, int(round((wave - 3) * 0.7)))
    elif style == "brute":
        counts = {
            "green": max(3, int(round((5 + wave * 1.0) * tier_scale))),
            "brute": max(1, int(round((wave * 0.95) * tier_scale))),
        }
        if wave >= 3:
            counts["purple"] = max(1, int(round((wave - 1) * 0.9)))
    elif style == "swarm":
        counts = {
            "green": int(round((7 + wave * 2.1) * tier_scale)),
            "purple": max(0, int(round((wave * 1.35) * tier_scale))) if wave >= 2 else 0,
        }
        if wave >= 5:
            counts["brute"] = max(1, int(round((wave - 3) * 0.7)))
    elif style == "boss_rush":
        counts = {
            "green": max(4, int(round((6 + wave * 1.2) * tier_scale))),
            "purple": max(2, int(round((2 + wave * 1.3) * tier_scale))) if wave >= 2 else 0,
            "brute": max(1, int(round((wave - 2) * 0.9))) if wave >= 3 else 0,
        }
        if wave == max(4, total // 2):
            counts["king"] = 1
        elif is_final:
            counts["king"] = 2 if level.difficulty == "hard" else 1
    else:  # balanced
        counts = {
            "green": max(4, int(round((5 + wave * 1.4) * tier_scale))),
        }
        if wave >= 2:
            counts["purple"] = max(1, int(round((wave * 1.15) * tier_scale)))
        if wave >= 4:
            counts["brute"] = max(1, int(round((wave - 2) * 0.85 * tier_scale)))

    # Weave new Phase 3 slime archetypes into mid/late waves
    if wave >= 4 and (level.difficulty != "easy" or wave >= 6):
        if style in ("brute", "boss_rush") or wave % 2 == 0:
            counts["armored"] = max(1, int(round((wave - 2) * 0.45 * tier_scale)))
    if wave >= 3 and (level.difficulty == "hard" or wave >= 5):
        if style in ("swarm", "swift", "balanced") or is_final:
            counts["splitter"] = max(1, int(round((wave - 2) * 0.40 * tier_scale)))
    if wave >= 5 and (level.difficulty != "easy" or is_final):
        counts["healer"] = max(1, (wave - 3) // 2)
    if wave >= 5 and level.difficulty != "easy":
        counts["shield"] = max(1, (wave - 3) // 2)
    if wave >= 6 and level.difficulty != "easy":
        counts["warden"] = max(1, (wave - 4) // 2)
    if wave >= 7 and (level.difficulty == "hard" or (level.difficulty == "medium" and is_final)):
        counts["bomber"] = max(1, (wave - 5) // 2)

    # Give non-intro finales a Slime King climax (and Overlord on Hard Lv 22-24!)
    if is_final and style != "intro" and total >= 7 and "king" not in counts:
        counts["king"] = 1
    if is_final and level.difficulty == "hard" and level.id >= 22:
        counts["overlord"] = 1

    # Clean zero entries
    counts = {k: int(v) for k, v in counts.items() if v > 0}
    hp_mult = level.enemy_hp_mult * (1.0 + 0.085 * (wave - 1))

    if "overlord" in counts:
        flavour = "The Slime Overlord descends!"
    elif "king" in counts:
        flavour = "The Slime Kings awaken!" if counts["king"] > 1 else "The Slime King awakens!"
    elif is_final:
        flavour = "Final wave - hold the line!"
    elif wave == 1:
        flavour = "%s is under attack!" % level.name
    elif "brute" in counts and wave == 4:
        flavour = "Rock brutes smash in!"
    elif "purple" in counts and wave == 2:
        flavour = "Swift slimes join the fray!"
    elif prog >= 0.7:
        flavour = "One last push ahead..."
    else:
        flavour = "They keep coming..."

    return counts, hp_mult, flavour


def calc_stars(core_hp: int, core_max: int) -> int:
    if core_max <= 0:
        return 1
    frac = core_hp / float(core_max)
    if frac >= 0.75:
        return 3
    if frac >= 0.40:
        return 2
    return 1


# ----------------------------------------------------------------------------
# Blitz mode presets (countdown survival on fresh procedural islands)
# ----------------------------------------------------------------------------
@dataclass(frozen=True)
class BlitzPreset:
    difficulty: str          # "easy" | "medium" | "hard"
    name: str
    duration: float          # seconds to survive
    portal_count: int
    node_count: int
    start_crystals: int
    core_hp: int
    enemy_hp_mult: float
    enemy_speed_mult: float
    spawn_base: float        # starting seconds between spawns
    spawn_min: float         # fastest seconds between spawns
    crystal_trickle: float   # passive crystals earned every trickle interval
    trickle_interval: float
    desc: str


BLITZ_PRESETS: dict[str, BlitzPreset] = {
    "easy": BlitzPreset(
        difficulty="easy", name="Easy Blitz", duration=180.0,
        portal_count=3, node_count=9, start_crystals=70, core_hp=120,
        enemy_hp_mult=0.88, enemy_speed_mult=0.98,
        spawn_base=2.2, spawn_min=0.95,
        crystal_trickle=4, trickle_interval=6.0,
        desc="Survive 3:00 of non-stop slimes across 3 portals.",
    ),
    "medium": BlitzPreset(
        difficulty="medium", name="Medium Blitz", duration=300.0,
        portal_count=4, node_count=8, start_crystals=60, core_hp=100,
        enemy_hp_mult=1.05, enemy_speed_mult=1.04,
        spawn_base=1.85, spawn_min=0.72,
        crystal_trickle=4, trickle_interval=7.0,
        desc="Hold the island for 5:00 against escalating rushes.",
    ),
    "hard": BlitzPreset(
        difficulty="hard", name="Hard Blitz", duration=420.0,
        portal_count=5, node_count=8, start_crystals=65, core_hp=85,
        enemy_hp_mult=1.25, enemy_speed_mult=1.10,
        spawn_base=1.55, spawn_min=0.55,
        crystal_trickle=5, trickle_interval=7.5,
        desc="Endure 7:00 of relentless surges and royal bosses.",
    ),
}


def blitz_stage_info(preset: BlitzPreset, elapsed: float):
    """Return (interval, hp_mult, tier_num, tier_label, kind_weights) at elapsed seconds."""
    prog = max(0.0, min(1.0, elapsed / max(1.0, preset.duration)))
    interval = preset.spawn_base + (preset.spawn_min - preset.spawn_base) * prog
    hp_mult = preset.enemy_hp_mult * (1.0 + 0.85 * prog)
    if prog < 0.22:
        return interval, hp_mult, 1, "SKIRMISH", [("green", 0.85), ("splitter", 0.15)]
    if prog < 0.48:
        return interval, hp_mult, 2, "SWIFT RUSH", [
            ("green", 0.42), ("purple", 0.34), ("splitter", 0.14), ("armored", 0.10),
        ]
    if prog < 0.75:
        return interval, hp_mult, 3, "BRUTE SURGE", [
            ("green", 0.20), ("purple", 0.20), ("brute", 0.16),
            ("armored", 0.12), ("splitter", 0.08), ("healer", 0.06),
            ("shield", 0.10), ("warden", 0.08),
        ]
    return interval, hp_mult, 4, "FINAL BLITZ", [
        ("green", 0.14), ("purple", 0.20), ("brute", 0.16),
        ("armored", 0.12), ("splitter", 0.08), ("healer", 0.06),
        ("shield", 0.10), ("warden", 0.08), ("bomber", 0.06),
    ]


def blitz_boss_times(preset: BlitzPreset) -> list[float]:
    """Seconds elapsed at which a Slime King spawns during a Blitz run."""
    d = preset.duration
    if preset.difficulty == "easy":
        return [d - 42.0]
    if preset.difficulty == "medium":
        return [d * 0.55, d - 45.0]
    return [d * 0.40, d * 0.70, d - 45.0]


# ----------------------------------------------------------------------------
# Save / load progress (stars per cleared level + Blitz best records)
# ----------------------------------------------------------------------------
def default_save_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), SAVE_FILENAME)


def load_full_progress(path: str | None = None) -> dict:
    p = path or default_save_path()
    data = {
        "stars": {}, "blitz": {}, "tech": set(),
        "achievements": set(),
        "stats": {"kills": 0, "crystals_mined": 0, "towers_built": 0, "bosses_killed": 0},
    }
    if not os.path.exists(p):
        return data
    try:
        with open(p, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        for k, v in raw.get("stars", {}).items():
            lvl_id = int(k)
            stars = max(0, min(3, int(v)))
            if lvl_id in LEVEL_BY_ID and stars > 0:
                data["stars"][lvl_id] = stars
        for diff, rec in raw.get("blitz", {}).items():
            if diff in BLITZ_PRESETS and isinstance(rec, dict):
                data["blitz"][diff] = {
                    "cleared": bool(rec.get("cleared", False)),
                    "best_time": float(rec.get("best_time", 0.0)),
                    "best_stars": max(0, min(3, int(rec.get("best_stars", 0)))),
                }
        tech_raw = raw.get("tech", [])
        if isinstance(tech_raw, list):
            data["tech"] = {str(tid) for tid in tech_raw}
        ach_raw = raw.get("achievements", [])
        if isinstance(ach_raw, list):
            data["achievements"] = {str(aid) for aid in ach_raw}
        stats_raw = raw.get("stats", {})
        if isinstance(stats_raw, dict):
            for k in data["stats"]:
                data["stats"][k] = max(0, int(stats_raw.get(k, 0)))
        return data
    except Exception:
        return data


def save_full_progress(stars_by_level: dict[int, int], blitz_records: dict | None = None,
                       path: str | None = None, unlocked_tech: set[str] | None = None,
                       achievements: set[str] | None = None,
                       stats: dict[str, int] | None = None) -> None:
    p = path or default_save_path()
    if unlocked_tech is None or achievements is None or stats is None:
        existing = load_full_progress(p)
        if unlocked_tech is None:
            unlocked_tech = existing["tech"]
        if achievements is None:
            achievements = existing["achievements"]
        if stats is None:
            stats = existing["stats"]
    try:
        payload = {
            "stars": {str(k): int(v) for k, v in sorted(stars_by_level.items()) if v > 0},
            "blitz": blitz_records or {},
            "tech": sorted(unlocked_tech),
            "achievements": sorted(achievements),
            "stats": {k: int(v) for k, v in stats.items()},
        }
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
    except Exception:
        pass


def load_progress(path: str | None = None) -> dict[int, int]:
    return load_full_progress(path)["stars"]


def save_progress(stars_by_level: dict[int, int], path: str | None = None) -> None:
    existing = load_full_progress(path)["blitz"]
    save_full_progress(stars_by_level, existing, path)
