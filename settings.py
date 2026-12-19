"""Tunable constants, balance tables and the icon/slot layout for ISOMETRIFY.

Keeping numbers out of the game logic makes the prototype easy to re-balance
and makes it obvious what the HUD needs to display.
"""

# ----------------------------------------------------------------------------
# Window / sheet geometry
# ----------------------------------------------------------------------------
WIDTH, HEIGHT = 1280, 800
FPS = 60

TITLE = "ISOMETRIFY - Crystal Defense"

CELL = 64                      # every spritesheet cell is 64x64
SHEET_COLS, SHEET_ROWS = 12, 8
TILE_W, TILE_H = 64, 32        # isometric diamond
HALF_W, HALF_H = TILE_W // 2, TILE_H // 2

WORLD_SIZE = 34

# Ocean animation: a slow, globally in-sync crossfade through the 3 water frames.
# One full cycle takes WATER_ANIM_CYCLE seconds (set 0.0 to make the sea completely still);
# WATER_ANIM_STEPS controls how finely each frame transition is blended.
WATER_ANIM_CYCLE = 24.0
WATER_ANIM_STEPS = 8

# ----------------------------------------------------------------------------
# Tile kinds
# ----------------------------------------------------------------------------
WATER = "water"
SAND = "sand"
GRASS = "grass"
MOSS = "moss"
PATH = "path"
COBBLE = "cobble"
STONE = "stone"
WASTE = "waste"

LAND_TILES = {GRASS, MOSS, PATH, COBBLE, STONE, SAND}
BUILDABLE_TILES = {GRASS, MOSS, PATH, COBBLE, STONE, SAND}

# ----------------------------------------------------------------------------
# Gameplay balance
# ----------------------------------------------------------------------------
START_CRYSTALS = 45
CORE_HP = 100
FIRST_BUILD_TIME = 18.0
BUILD_TIME = 9.0
REPAIR_COST = 20
REPAIR_AMOUNT = 30
EARLY_CALL_BONUS = 5
WAVES_TO_WIN = 8

PLAYER_SPEED = 4.3            # tiles / second
PLAYER_RADIUS = 0.30          # tiles
MINE_RANGE = 2.35             # tiles
MINE_HIT_TIME = 0.36          # seconds per swing that lands
CRYSTAL_NODE_CHARGES = 4
CRYSTAL_PER_HIT = 5           # 4 hits x 5 = 20 crystals per node
NODE_COUNT = 8

# Phase 2: active play & economy tuning
DASH_SPEED_MULT = 2.6
DASH_DURATION = 0.16
DASH_COOLDOWN = 2.2
STRIKE_RANGE = 1.85
STRIKE_DAMAGE = 8
STRIKE_STUN = 0.75
STRIKE_COOLDOWN = 0.42
STRIKE_KNOCKBACK = 0.55
AURA_RANGE = 2.25
AURA_RATE_MULT = 1.20
NODE_RESPAWN_TIME_CAMPAIGN = 42.0
NODE_RESPAWN_TIME_BLITZ = 30.0
ZOOM_MIN = 0.75
ZOOM_MAX = 1.45

# Building definitions.
# costs: [build, upgrade lvl1->2, upgrade lvl2->3]
# stats: one entry per level (1..3)
BUILD_DEFS = {
    "spire": {
        "name": "Arrow Spire",
        "desc": "Rapid single-target arrows.\nReliable all-round defence.",
        "sprite": ["bld_spire_1", "bld_spire_2", "bld_spire_3"],
        "icon": "icon_spire",
        "costs": [30, 25, 45],
        "build_time": 2.0,
        "damage": [12, 20, 32],
        "range": [3.2, 3.7, 4.2],
        "cooldown": [0.55, 0.45, 0.35],
        "hp": [90, 110, 130],
        "fire_sound": None,
    },
    "frost": {
        "name": "Frost Crystal",
        "desc": "Pulses icy waves that damage\nand slow nearby slimes.",
        "sprite": ["bld_frost_1", "bld_frost_2", "bld_frost_3"],
        "icon": "icon_frost",
        "costs": [45, 40, 60],
        "build_time": 2.8,
        "damage": [5, 9, 14],
        "range": [2.5, 2.9, 3.3],
        "cooldown": [1.35, 1.15, 0.95],
        "hp": [100, 120, 140],
        "slow": 0.5,
        "slow_time": [1.6, 1.9, 2.2],
    },
    "mortar": {
        "name": "Ember Mortar",
        "desc": "Lobs firebombs that deal\nheavy splash damage.",
        "sprite": ["bld_mortar_1", "bld_mortar_2", "bld_mortar_3"],
        "icon": "icon_mortar",
        "costs": [70, 55, 70],
        "build_time": 4.2,
        "damage": [26, 40, 58],
        "range": [4.0, 4.4, 4.8],
        "cooldown": [2.1, 1.9, 1.6],
        "hp": [110, 130, 150],
        "splash": [1.15, 1.3, 1.45],
    },
    "tesla": {
        "name": "Arc Spire",
        "desc": "Chains lightning to nearby\nslimes. Ignores armor.",
        "sprite": ["bld_tesla_1", "bld_tesla_2", "bld_tesla_3"],
        "icon": "icon_tesla",
        "costs": [65, 50, 75],
        "build_time": 3.8,
        "essence_cost": 1,
        "damage": [14, 22, 34],
        "range": [3.0, 3.4, 3.8],
        "cooldown": [1.15, 1.0, 0.85],
        "hp": [95, 115, 135],
        "chain": [2, 3, 4],
    },
    "laser": {
        "name": "Laser Obelisk",
        "desc": "Continuous beam that ramps\ndamage vs bosses & tanks.",
        "sprite": ["bld_laser_1", "bld_laser_2", "bld_laser_3"],
        "icon": "icon_laser",
        "costs": [85, 65, 90],
        "build_time": 5.0,
        "essence_cost": 3,
        "damage": [10, 16, 24],      # per tick (0.25s) * ramp
        "range": [3.8, 4.3, 4.8],
        "cooldown": [0.25, 0.25, 0.25],
        "hp": [100, 125, 150],
    },
    "trap": {
        "name": "Flame Trap",
        "desc": "Burns & slows slimes crossing\nthis tile. Pair with Walls!",
        "sprite": ["bld_trap_1", "bld_trap_2", "bld_trap_3"],
        "icon": "icon_trap",
        "costs": [35, 30, 45],
        "build_time": 1.8,
        "essence_cost": 1,
        "damage": [6, 10, 15],
        "range": [1.15, 1.35, 1.55],
        "cooldown": [0.65, 0.55, 0.45],
        "hp": [999, 999, 999],
        "walkable": True,
    },
    "harvester": {
        "name": "Crystal Drill",
        "desc": "Passively extracts crystals\nover time while intact.",
        "sprite": ["bld_harvester_1", "bld_harvester_2", "bld_harvester_3"],
        "icon": "icon_harvester",
        "costs": [55, 45, 65],
        "build_time": 3.2,
        "damage": [0, 0, 0],
        "range": [1.5, 1.5, 1.5],
        "cooldown": [6.5, 5.2, 4.0],
        "hp": [85, 105, 125],
        "yield": [6, 9, 13],
    },
    "wall": {
        "name": "Stone Wall",
        "desc": "Sturdy barricade that blocks\nand redirects slime paths.",
        "sprite": ["bld_wall_1", "bld_wall_2", "bld_wall_3"],
        "icon": "icon_wall",
        "costs": [15, 15, 25],
        "build_time": 1.5,
        "damage": [0, 0, 0],
        "range": [0.0, 0.0, 0.0],
        "cooldown": [99.0, 99.0, 99.0],
        "hp": [220, 340, 480],
    },
}

# Hotbar. kind 'tool' -> pickaxe, 'repair' -> repair core, 'build' -> tower type
SLOTS = [
    {
        "id": "pick",
        "kind": "tool",
        "name": "Pickaxe",
        "cost": 0,
        "sprite": "icon_pickaxe",
        "desc": "Hold SPACE/LMB to mine nodes\nor strike & stun nearby slimes.",
    },
    {
        "id": "spire",
        "kind": "build",
        "name": "Arrow Spire",
        "cost": BUILD_DEFS["spire"]["costs"][0],
        "sprite": BUILD_DEFS["spire"]["icon"],
        "desc": BUILD_DEFS["spire"]["desc"] + "\nBuild cost: 30",
    },
    {
        "id": "frost",
        "kind": "build",
        "name": "Frost Crystal",
        "cost": BUILD_DEFS["frost"]["costs"][0],
        "sprite": BUILD_DEFS["frost"]["icon"],
        "desc": BUILD_DEFS["frost"]["desc"] + "\nBuild cost: 45",
    },
    {
        "id": "mortar",
        "kind": "build",
        "name": "Ember Mortar",
        "cost": BUILD_DEFS["mortar"]["costs"][0],
        "sprite": BUILD_DEFS["mortar"]["icon"],
        "desc": BUILD_DEFS["mortar"]["desc"] + "\nBuild cost: 70",
    },
    {
        "id": "tesla",
        "kind": "build",
        "name": "Arc Spire",
        "cost": BUILD_DEFS["tesla"]["costs"][0],
        "essence": BUILD_DEFS["tesla"].get("essence_cost", 0),
        "sprite": BUILD_DEFS["tesla"]["icon"],
        "desc": BUILD_DEFS["tesla"]["desc"] + "\nCost: 65 + 1 Essence",
    },
    {
        "id": "laser",
        "kind": "build",
        "name": "Laser Obelisk",
        "cost": BUILD_DEFS["laser"]["costs"][0],
        "essence": BUILD_DEFS["laser"].get("essence_cost", 0),
        "sprite": BUILD_DEFS["laser"]["icon"],
        "desc": BUILD_DEFS["laser"]["desc"] + "\nCost: 85 + 3 Essence",
    },
    {
        "id": "trap",
        "kind": "build",
        "name": "Flame Trap",
        "cost": BUILD_DEFS["trap"]["costs"][0],
        "essence": BUILD_DEFS["trap"].get("essence_cost", 0),
        "sprite": BUILD_DEFS["trap"]["icon"],
        "desc": BUILD_DEFS["trap"]["desc"] + "\nCost: 35 + 1 Essence",
    },
    {
        "id": "harvester",
        "kind": "build",
        "name": "Crystal Drill",
        "cost": BUILD_DEFS["harvester"]["costs"][0],
        "sprite": BUILD_DEFS["harvester"]["icon"],
        "desc": BUILD_DEFS["harvester"]["desc"] + "\nBuild cost: 55",
    },
    {
        "id": "wall",
        "kind": "build",
        "name": "Stone Wall",
        "cost": BUILD_DEFS["wall"]["costs"][0],
        "sprite": BUILD_DEFS["wall"]["icon"],
        "desc": BUILD_DEFS["wall"]["desc"] + "\nBuild cost: 15",
    },
    {
        "id": "repair",
        "kind": "repair",
        "name": "Repair Camp",
        "cost": REPAIR_COST,
        "sprite": "icon_repair",
        "desc": f"Restore {REPAIR_AMOUNT} HP to the camp core.\nClick to use (one cast).",
    },
]

# ----------------------------------------------------------------------------
# Enemies
# ----------------------------------------------------------------------------
ENEMY_DEFS = {
    "green": {
        "name": "Green Slime",
        "prefix": "slime_green",
        "hp": 30,
        "speed": 1.25,
        "damage": 4,
        "reward": 3,
        "radius": 0.30,
        "anim_fps": 7.0,
        "hop": 2.0,
    },
    "purple": {
        "name": "Swift Slime",
        "prefix": "slime_purple",
        "hp": 24,
        "speed": 2.05,
        "damage": 3,
        "reward": 4,
        "radius": 0.27,
        "anim_fps": 10.0,
        "hop": 3.0,
    },
    "brute": {
        "name": "Rock Brute",
        "prefix": "slime_brute",
        "hp": 150,
        "speed": 0.80,
        "damage": 11,
        "reward": 10,
        "essence": 1,
        "radius": 0.40,
        "anim_fps": 5.0,
        "hop": 1.5,
    },
    "king": {
        "name": "Slime King",
        "prefix": "slime_king",
        "hp": 560,
        "speed": 0.62,
        "damage": 22,
        "reward": 40,
        "essence": 4,
        "radius": 0.50,
        "anim_fps": 4.5,
        "hop": 2.5,
        "boss": True,
    },
    "healer": {
        "name": "Moss Healer",
        "prefix": "slime_healer",
        "hp": 44,
        "speed": 1.15,
        "damage": 3,
        "reward": 6,
        "essence": 1,
        "radius": 0.29,
        "anim_fps": 6.5,
        "hop": 2.0,
        "heal_amount": 10,
        "heal_interval": 3.2,
        "heal_range": 2.3,
    },
    "armored": {
        "name": "Iron Slime",
        "prefix": "slime_armored",
        "hp": 76,
        "speed": 0.98,
        "damage": 7,
        "reward": 7,
        "essence": 1,
        "radius": 0.34,
        "anim_fps": 5.5,
        "hop": 1.6,
        "armor": 0.5,  # 50% damage reduction against arrows
    },
    "splitter": {
        "name": "Split Slime",
        "prefix": "slime_splitter",
        "hp": 52,
        "speed": 1.22,
        "damage": 5,
        "reward": 5,
        "essence": 1,
        "radius": 0.33,
        "anim_fps": 6.8,
        "hop": 2.2,
        "split_count": 2,
    },
    "mini": {
        "name": "Mini Slime",
        "prefix": "slime_mini",
        "hp": 14,
        "speed": 2.10,
        "damage": 2,
        "reward": 2,
        "radius": 0.20,
        "anim_fps": 11.0,
        "hop": 2.8,
    },
    "shield": {
        "name": "Shield Slime",
        "prefix": "slime_shield",
        "hp": 42,
        "speed": 1.32,
        "damage": 5,
        "reward": 6,
        "essence": 1,
        "shield_hits": 2,
        "radius": 0.31,
        "anim_fps": 7.5,
        "hop": 2.0,
    },
    "warden": {
        "name": "Warden Slime",
        "prefix": "slime_warden",
        "hp": 96,
        "speed": 1.02,
        "damage": 8,
        "reward": 9,
        "essence": 1,
        "magic_resist": 0.45,
        "radius": 0.35,
        "anim_fps": 5.8,
        "hop": 1.8,
    },
    "bomber": {
        "name": "Siege Bomber",
        "prefix": "slime_bomber",
        "hp": 60,
        "speed": 1.38,
        "damage": 18,
        "reward": 8,
        "essence": 2,
        "explode_on_death": True,
        "radius": 0.34,
        "anim_fps": 8.0,
        "hop": 2.4,
    },
    "overlord": {
        "name": "Slime Overlord",
        "prefix": "slime_overlord",
        "hp": 860,
        "speed": 0.56,
        "damage": 28,
        "reward": 65,
        "essence": 6,
        "radius": 0.54,
        "anim_fps": 4.2,
        "hop": 2.2,
        "boss": True,
        "heal_amount": 18,
        "heal_interval": 4.5,
        "heal_range": 3.0,
        "summon_interval": 6.5,
    },
}

ENEMY_ATTACK_INTERVAL = 0.8
SLIME_COLORS = {
    "green": ((86, 209, 104), (52, 166, 76), (160, 242, 170)),
    "purple": ((168, 116, 255), (120, 80, 212), (216, 186, 255)),
    "brute": ((255, 122, 69), (202, 76, 38), (255, 180, 138)),
    "king": ((79, 172, 255), (44, 116, 204), (162, 216, 255)),
    "healer": ((74, 232, 184), (40, 166, 128), (180, 255, 230)),
    "armored": ((168, 182, 202), (98, 112, 132), (222, 234, 248)),
    "splitter": ((228, 224, 78), (166, 152, 32), (255, 252, 162)),
    "mini": ((208, 232, 92), (144, 170, 42), (242, 255, 176)),
    "shield": ((92, 206, 255), (42, 130, 198), (196, 240, 255)),
    "warden": ((186, 120, 255), (118, 60, 190), (232, 198, 255)),
    "bomber": ((255, 96, 84), (178, 42, 34), (255, 190, 150)),
    "overlord": ((255, 86, 164), (172, 32, 102), (255, 186, 222)),
}

# Explicit wave recipe for the hand-tuned campaign (waves 1..8).
# Keys are enemy kinds; values are counts.
WAVE_TABLE = {
    1: {"green": 6},
    2: {"green": 8},
    3: {"green": 8, "purple": 3},
    4: {"green": 9, "purple": 5},
    5: {"green": 8, "purple": 5, "brute": 3},
    6: {"green": 11, "purple": 8, "brute": 4},
    7: {"green": 12, "purple": 10, "brute": 6},
    8: {"green": 10, "purple": 12, "brute": 6, "king": 1},
}

WAVE_FLAVOUR = {
    1: "Green slimes approach!",
    2: "They keep coming...",
    3: "Swift slimes join the fray!",
    4: "Faster and hungrier.",
    5: "Rock brutes smash in!",
    6: "The swarm thickens.",
    7: "One last push before the King...",
    8: "The Slime King awakens!",
}


def wave_recipe(wave):
    """Return (counts_dict, health_multiplier) for any wave number."""
    if wave in WAVE_TABLE:
        return dict(WAVE_TABLE[wave]), 1.0 + 0.09 * (wave - 1)
    over = wave - WAVES_TO_WIN
    counts = {
        "green": 10 + wave,
        "purple": 8 + wave,
        "brute": 3 + wave // 2,
    }
    if wave % 4 == 0:
        counts["king"] = 1 + over // 8
    return counts, 1.35 ** over


def wave_flavour(wave):
    if wave in WAVE_FLAVOUR:
        return WAVE_FLAVOUR[wave]
    return "Endless wave %d - stay sharp!" % wave


def wave_bonus(wave):
    return 8 + wave * 2


# ----------------------------------------------------------------------------
# Palette used by UI (kept in one place so the HUD looks coherent)
# ----------------------------------------------------------------------------
UI_BG = (15, 19, 34)
UI_PANEL = (22, 27, 48, 226)
UI_PANEL_HI = (34, 42, 72, 238)
UI_BORDER = (72, 90, 138, 190)
UI_BORDER_HI = (130, 166, 236, 230)
UI_TEXT = (236, 241, 255)
UI_MUTED = (148, 162, 196)
UI_AMBER = (255, 192, 84)
UI_AMBER_DARK = (196, 128, 40)
UI_CYAN = (110, 228, 246)
UI_GREEN = (118, 226, 138)
UI_RED = (255, 108, 112)
UI_BLUE = (124, 190, 255)
UI_GOLD = (250, 208, 78)
UI_ESSENCE = (212, 136, 255)
