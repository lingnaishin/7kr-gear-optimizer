"""Gear sets, stats, and recommendation presets.

Set numbers follow the public November 2026 guide. A 4-piece bonus replaces
the 2-piece bonus; it does not add on top of it. Edit them in the app if a
patch changes the values.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SET_FILE = DATA / "set_overrides.json"

# sub_step is one substat roll, from 7K Atlas gear_stat_scaling.js
# (value = step * rolls, rolls 1..5). A fresh line is 1 roll.
STATS: dict[str, dict] = {
    "atk_flat": {"name": "Physical Attack", "unit": ""},
    "atk_pct": {"name": "Physical Attack %", "unit": "%"},
    "matk_flat": {"name": "Magic Attack", "unit": ""},
    "matk_pct": {"name": "Magic Attack %", "unit": "%"},
    "all_atk_flat": {"name": "All Attack", "unit": "", "sub_step": 50},
    "all_atk_pct": {"name": "All Attack %", "unit": "%", "sub_step": 5},
    "hp_flat": {"name": "HP", "unit": "", "sub_step": 180},
    "hp_pct": {"name": "HP %", "unit": "%", "sub_step": 5},
    "def_flat": {"name": "Defense", "unit": "", "sub_step": 30},
    "def_pct": {"name": "Defense %", "unit": "%", "sub_step": 5},
    "crit_rate": {"name": "Crit Rate", "unit": "%", "sub_step": 4},
    "crit_damage": {"name": "Crit Damage", "unit": "%", "sub_step": 6},
    "weakness_chance": {"name": "Weakness Hit Chance", "unit": "%", "sub_step": 5},
    "weakness_damage": {"name": "Weakness Hit Damage", "unit": "%"},
    "speed": {"name": "Speed", "unit": "", "sub_step": 4},
    "block_rate": {"name": "Block Rate", "unit": "%", "sub_step": 4},
    "block_reduction": {"name": "Block Damage Reduction", "unit": "%"},
    "dmg_dealt": {"name": "Damage Dealt", "unit": "%"},
    "boss_dmg": {"name": "Boss Damage", "unit": "%"},
    "ignore_def": {"name": "Ignore Defense", "unit": "%"},
    "effect_hit": {"name": "Effect Hit Rate", "unit": "%", "sub_step": 5},
    "effect_res": {"name": "Effect Resistance", "unit": "%", "sub_step": 5},
    "effect_prob": {"name": "Effect Probability", "unit": "%"},
    "healing_received": {"name": "Healing Received", "unit": "%"},
    "dmg_reduction": {"name": "Damage Reduction", "unit": "%"},
    "cc_immunity": {"name": "CC Immunity", "unit": "turns"},
}

# Stats where the same icon can roll a percent or a flat number.
SPLIT_STATS = {
    "atk": ("atk_pct", "atk_flat"),
    "matk": ("matk_pct", "matk_flat"),
    "all_atk": ("all_atk_pct", "all_atk_flat"),
    "hp": ("hp_pct", "hp_flat"),
    "def": ("def_pct", "def_flat"),
}

PHYSICAL_ATTACK = {"atk", "atk_flat", "atk_pct"}
MAGIC_ATTACK = {"matk", "matk_flat", "matk_pct"}


def attack_kind(stat: str, template: str = "") -> str:
    """The base stat above the main stat is what makes a weapon physical or magic."""
    if template.startswith("physical_attack") or stat in PHYSICAL_ATTACK:
        return "physical"
    if template.startswith("magic_attack") or stat in MAGIC_ATTACK:
        return "magic"
    return ""

DEFAULT_SETS: dict[str, dict] = {
    "vanguard": {
        "name": "Vanguard",
        "two": {"all_atk_pct": 20},
        "four": {"all_atk_pct": 45, "effect_hit": 20},
    },
    "bounty_tracker": {
        "name": "Bounty Tracker",
        "two": {"weakness_chance": 15},
        "four": {"weakness_chance": 35, "weakness_damage": 35},
    },
    "paladin": {
        "name": "Paladin",
        "two": {"hp_pct": 17},
        "four": {"hp_pct": 40, "healing_received": 20},
    },
    "gatekeeper": {
        "name": "Gatekeeper",
        "two": {"block_rate": 15},
        "four": {"block_rate": 30, "block_reduction": 10},
    },
    "guardian": {
        "name": "Guardian",
        "two": {"def_pct": 20},
        "four": {"def_pct": 45, "effect_res": 20},
    },
    "assassin": {
        "name": "Assassin",
        "two": {"crit_rate": 15},
        "four": {"crit_rate": 30, "ignore_def": 15},
    },
    "avenger": {
        "name": "Avenger",
        "two": {"dmg_dealt": 15},
        "four": {"dmg_dealt": 30, "boss_dmg": 40},
    },
    "spellweaver": {
        "name": "Spellweaver",
        "two": {"effect_hit": 17},
        "four": {"effect_hit": 35, "effect_prob": 10},
    },
    "orchestrator": {
        "name": "Orchestrator",
        "two": {"effect_res": 17},
        "four": {"effect_res": 35, "cc_immunity": 1},
    },
}

PRESETS = [
    {
        "id": "pve_boss",
        "name": "PvE boss dealer",
        "targets": [
            {"stat": "crit_rate", "minimum": 100, "mode": "minimum"},
            {"stat": "weakness_chance", "minimum": 0, "mode": "maximize"},
            {"stat": "crit_damage", "minimum": 0, "mode": "maximize"},
            {"stat": "boss_dmg", "minimum": 0, "mode": "maximize"},
            {"stat": "all_atk_pct", "minimum": 0, "mode": "maximize"},
        ],
    },
    {
        "id": "pvp_attacker",
        "name": "PvP attacker",
        "targets": [
            {"stat": "speed", "minimum": 0, "mode": "maximize"},
            {"stat": "crit_rate", "minimum": 100, "mode": "minimum"},
            {"stat": "weakness_chance", "minimum": 0, "mode": "maximize"},
            {"stat": "crit_damage", "minimum": 0, "mode": "maximize"},
            {"stat": "all_atk_pct", "minimum": 0, "mode": "maximize"},
        ],
    },
    {
        "id": "support",
        "name": "Support",
        "targets": [
            {"stat": "effect_res", "minimum": 0, "mode": "maximize"},
            {"stat": "hp_pct", "minimum": 0, "mode": "maximize"},
            {"stat": "block_rate", "minimum": 0, "mode": "maximize"},
            {"stat": "speed", "minimum": 0, "mode": "maximize"},
            {"stat": "def_pct", "minimum": 0, "mode": "maximize"},
        ],
    },
    {
        "id": "tank",
        "name": "Tank",
        "targets": [
            {"stat": "block_rate", "minimum": 0, "mode": "maximize"},
            {"stat": "def_pct", "minimum": 0, "mode": "maximize"},
            {"stat": "hp_pct", "minimum": 0, "mode": "maximize"},
            {"stat": "dmg_reduction", "minimum": 0, "mode": "maximize"},
            {"stat": "effect_res", "minimum": 0, "mode": "maximize"},
        ],
    },
]


def stat_list() -> list[dict]:
    return [{"id": key, **value} for key, value in STATS.items()]


def load_sets() -> dict[str, dict]:
    sets = {key: json.loads(json.dumps(value)) for key, value in DEFAULT_SETS.items()}
    if SET_FILE.exists():
        overrides = json.loads(SET_FILE.read_text(encoding="utf-8"))
        for key, value in overrides.items():
            if key in sets and isinstance(value, dict):
                sets[key].update({k: v for k, v in value.items() if k in ("name", "two", "four")})
    return sets


def save_sets(sets: dict) -> dict[str, dict]:
    DATA.mkdir(parents=True, exist_ok=True)
    clean = {}
    known = load_sets()
    for key in DEFAULT_SETS:
        incoming = sets.get(key) or {}
        base = known[key]
        clean[key] = {
            "name": str(incoming.get("name") or base["name"]),
            "two": {k: float(v) for k, v in (incoming.get("two") or base["two"]).items()},
            "four": {k: float(v) for k, v in (incoming.get("four") or base["four"]).items()},
        }
    SET_FILE.write_text(json.dumps(clean, indent=2), encoding="utf-8")
    return clean
