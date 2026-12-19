"""Achievements & Badges system for ISOMETRIFY.

Tracks lifetime stats (kills, crystals mined, towers built, bosses killed) and
checks progress against 16 badges across Bronze, Silver, Gold, and Platinum tiers.
"""

from __future__ import annotations

from dataclasses import dataclass

from levels import LEVELS
from tech_tree import TECH_NODES

RARITY_META = {
    "bronze": {"label": "BRONZE", "color": (214, 148, 92)},
    "silver": {"label": "SILVER", "color": (196, 210, 232)},
    "gold": {"label": "GOLD", "color": (250, 208, 78)},
    "platinum": {"label": "PLATINUM", "color": (124, 232, 255)},
}


@dataclass(frozen=True)
class AchievementDef:
    id: str
    name: str
    desc: str
    rarity: str          # "bronze" | "silver" | "gold" | "platinum"
    metric: str          # stat / progress key
    target: int


ACHIEVEMENTS: tuple[AchievementDef, ...] = (
    # Combat
    AchievementDef("first_blood", "First Splash", "Defeat your first slime.", "bronze", "kills", 1),
    AchievementDef("slime_hunter", "Slime Hunter", "Defeat 100 slimes total.", "silver", "kills", 100),
    AchievementDef("slime_slayer", "Slime Slayer", "Defeat 500 slimes total.", "gold", "kills", 500),
    AchievementDef("boss_breaker", "Royal Breaker", "Defeat a Slime King or Overlord.", "gold", "bosses_killed", 1),
    # Economy & Building
    AchievementDef("prospector", "Crystal Prospector", "Mine 100 crystals total.", "bronze", "crystals_mined", 100),
    AchievementDef("tycoon", "Shard Tycoon", "Mine 1,000 crystals total.", "gold", "crystals_mined", 1000),
    AchievementDef("architect", "Island Architect", "Build 10 towers total.", "bronze", "towers_built", 10),
    AchievementDef("master_builder", "Grand Fortress", "Build 50 towers total.", "silver", "towers_built", 50),
    # Campaign
    AchievementDef("first_clear", "Island Saved", "Clear any Campaign level.", "bronze", "campaign_cleared", 1),
    AchievementDef("three_star", "Perfectionist", "Earn 3 stars on any Campaign level.", "silver", "three_star_levels", 1),
    AchievementDef("hard_clear", "Against All Odds", "Clear a Hard Campaign level.", "gold", "hard_cleared", 1),
    AchievementDef("campaign_master", "Legend of Isometrify", "Clear all 24 Campaign levels.", "platinum", "campaign_cleared", len(LEVELS)),
    # Blitz & Tech
    AchievementDef("blitz_survivor", "Blitz Survivor", "Survive any Blitz countdown.", "silver", "blitz_cleared", 1),
    AchievementDef("blitz_hard", "Hardcore Blitz", "Survive Hard Blitz (7:00).", "platinum", "blitz_hard_cleared", 1),
    AchievementDef("tech_novice", "First Research", "Unlock your first Tech Tree node.", "bronze", "tech_unlocked", 1),
    AchievementDef("tech_master", "Grand Scholar", "Unlock all 16 Tech Tree nodes.", "platinum", "tech_unlocked", len(TECH_NODES)),
)

ACHIEVEMENT_BY_ID = {a.id: a for a in ACHIEVEMENTS}


def default_stats() -> dict[str, int]:
    return {
        "kills": 0,
        "crystals_mined": 0,
        "towers_built": 0,
        "bosses_killed": 0,
    }


def metric_value(metric: str, stats: dict[str, int], campaign_stars: dict[int, int],
                 blitz_progress: dict, unlocked_tech: set[str]) -> int:
    if metric in stats:
        return int(stats[metric])
    if metric == "campaign_cleared":
        return sum(1 for v in campaign_stars.values() if v > 0)
    if metric == "three_star_levels":
        return sum(1 for v in campaign_stars.values() if v >= 3)
    if metric == "hard_cleared":
        return sum(1 for lv in LEVELS if lv.difficulty == "hard" and campaign_stars.get(lv.id, 0) > 0)
    if metric == "blitz_cleared":
        return sum(1 for r in blitz_progress.values() if r.get("cleared"))
    if metric == "blitz_hard_cleared":
        return 1 if blitz_progress.get("hard", {}).get("cleared") else 0
    if metric == "tech_unlocked":
        return len(unlocked_tech)
    return 0


def check_new_achievements(unlocked: set[str], stats: dict[str, int],
                           campaign_stars: dict[int, int], blitz_progress: dict,
                           unlocked_tech: set[str]) -> list[AchievementDef]:
    """Return any newly satisfied AchievementDefs and add their IDs to unlocked."""
    newly = []
    for ach in ACHIEVEMENTS:
        if ach.id in unlocked:
            continue
        val = metric_value(ach.metric, stats, campaign_stars, blitz_progress, unlocked_tech)
        if val >= ach.target:
            unlocked.add(ach.id)
            newly.append(ach)
    return newly
