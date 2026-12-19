"""Persistent 4-branch, 16-node Technology Tree for ISOMETRIFY.

Tech Points (TP) are earned automatically from Campaign stars (1 star = 1 TP)
and Blitz stars (1 star = 1 TP), plus STARTER_TP free points so players can
immediately unlock their first technologies.
"""

from __future__ import annotations

from dataclasses import dataclass

from settings import UI_CYAN, UI_GREEN, UI_AMBER, UI_RED

STARTER_TP = 3

BRANCHES = ("economy", "defense", "weapons", "prospector")

BRANCH_META = {
    "economy": {"label": "ECONOMY", "color": UI_CYAN},
    "defense": {"label": "DEFENSE", "color": UI_GREEN},
    "weapons": {"label": "WEAPONS", "color": UI_AMBER},
    "prospector": {"label": "PROSPECTOR", "color": UI_RED},
}


@dataclass(frozen=True)
class TechNode:
    id: str
    branch: str
    tier: int                # 1..4
    name: str
    cost: int                # Tech Points required
    requires: str | None     # prerequisite node id
    desc: str                # concise 1-line effect description
    unlocks_building: str | None = None


TECH_NODES: tuple[TechNode, ...] = (
    # ---- Economy
    TechNode("econ_deep_veins", "economy", 1, "Deep Veins", 1, None,
             "+40% crystals per mining hit."),
    TechNode("econ_harvester", "economy", 2, "Crystal Drill", 2, "econ_deep_veins",
             "Unlocks the Crystal Drill passive harvester.", unlocks_building="harvester"),
    TechNode("econ_essence", "economy", 3, "Essence Refining", 3, "econ_harvester",
             "+50% Essence dropped by elite & boss slimes."),
    TechNode("econ_market", "economy", 4, "Market Mastery", 4, "econ_essence",
             "75% sell refund & +5 early-call bonus."),

    # ---- Defense
    TechNode("def_wall", "defense", 1, "Stone Wall", 1, None,
             "Unlocks the Stone Wall barricade.", unlocks_building="wall"),
    TechNode("def_masonry", "defense", 2, "Reinforced Masonry", 2, "def_wall",
             "+30% max HP on all towers & walls."),
    TechNode("def_trap", "defense", 3, "Flame Trap", 3, "def_masonry",
             "Unlocks the Flame Trap burning ground tile.", unlocks_building="trap"),
    TechNode("def_auto_repair", "defense", 4, "Auto-Masonry", 4, "def_trap",
             "Towers regen 12% HP on wave clear (and in Blitz)."),

    # ---- Weapons
    TechNode("wpn_fletching", "weapons", 1, "Sharp Fletching", 1, None,
             "+20% Arrow Spire damage."),
    TechNode("wpn_frost", "weapons", 2, "Frost Mastery", 2, "wpn_fletching",
             "+25% Frost damage & slow duration."),
    TechNode("wpn_tesla", "weapons", 3, "Arc Spire", 3, "wpn_frost",
             "Unlocks the Arc Spire chain-lightning tower.", unlocks_building="tesla"),
    TechNode("wpn_laser", "weapons", 4, "Laser Obelisk", 4, "wpn_tesla",
             "Unlocks the Laser Obelisk anti-boss beam tower.", unlocks_building="laser"),

    # ---- Prospector
    TechNode("pro_boots", "prospector", 1, "Fleet Boots", 1, None,
             "+18% move speed & -25% dash cooldown."),
    TechNode("pro_pick", "prospector", 2, "Heavy Pickaxe", 2, "pro_boots",
             "+60% pickaxe strike damage & +0.4s stun."),
    TechNode("pro_aura", "prospector", 3, "Command Aura", 3, "pro_pick",
             "Tower aura boosts fire rate to +35% & +0.6 range."),
    TechNode("pro_magnet", "prospector", 4, "Crystal Reach", 4, "pro_aura",
             "+25% mining range & +10 Core HP per wave clear."),
)

TECH_BY_ID = {n.id: n for n in TECH_NODES}
BUILDING_TECH_REQ = {
    n.unlocks_building: n.id for n in TECH_NODES if n.unlocks_building
}


def nodes_for_branch(branch: str) -> list[TechNode]:
    return sorted((n for n in TECH_NODES if n.branch == branch), key=lambda n: n.tier)


def total_tp_earned(campaign_stars: dict[int, int], blitz_records: dict) -> int:
    c_stars = sum(max(0, int(v)) for v in campaign_stars.values())
    b_stars = sum(max(0, int(r.get("best_stars", 0))) for r in blitz_records.values())
    return STARTER_TP + c_stars + b_stars


def spent_tp(unlocked: set[str]) -> int:
    return sum(TECH_BY_ID[tid].cost for tid in unlocked if tid in TECH_BY_ID)


def available_tp(campaign_stars: dict[int, int], blitz_records: dict, unlocked: set[str]) -> int:
    return max(0, total_tp_earned(campaign_stars, blitz_records) - spent_tp(unlocked))


def can_unlock(node_id: str, unlocked: set[str], avail_tp: int) -> tuple[bool, str]:
    node = TECH_BY_ID.get(node_id)
    if node is None:
        return False, "Unknown tech"
    if node_id in unlocked:
        return False, "Unlocked"
    if node.requires is not None and node.requires not in unlocked:
        return False, "Requires %s" % TECH_BY_ID[node.requires].name
    if avail_tp < node.cost:
        return False, "Need %d TP" % node.cost
    return True, "Ready"


def is_building_unlocked(kind: str, unlocked: set[str]) -> bool:
    req = BUILDING_TECH_REQ.get(kind)
    return req is None or req in unlocked
