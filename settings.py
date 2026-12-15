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
        "damage": [26, 40, 58],
        "range": [4.0, 4.4, 4.8],
        "cooldown": [2.1, 1.9, 1.6],
        "hp": [110, 130, 150],
        "splash": [1.15, 1.3, 1.45],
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
        "desc": "Hold SPACE or left mouse near\na crystal node to mine shards.",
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
        "radius": 0.50,
        "anim_fps": 4.5,
        "hop": 2.5,
        "boss": True,
    },
}

ENEMY_ATTACK_INTERVAL = 0.8
SLIME_COLORS = {
    "green": ((86, 209, 104), (52, 166, 76), (160, 242, 170)),
    "purple": ((168, 116, 255), (120, 80, 212), (216, 186, 255)),
    "brute": ((255, 122, 69), (202, 76, 38), (255, 180, 138)),
    "king": ((79, 172, 255), (44, 116, 204), (162, 216, 255)),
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
