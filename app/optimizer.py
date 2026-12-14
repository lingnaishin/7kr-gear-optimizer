"""Pick a loadout that meets "at least" goals, then pushes the other stats up.

"At least" goals are met from top to bottom. A higher one is never dropped to
raise something under it. Every "as high as possible" stat is added into one
total, and that total is what the search maximizes. A 4-piece set bonus
replaces that set's 2-piece bonus. Two different 2-piece sets can be worn
together. Accessories add their stats and do not count toward a set.
Two pieces are the same item when the set, equipment type, main stat, and
all four substat lines match. That item is equipped once. Two combinations
are two full equips: the second is chosen from pieces the first did not use.
"""

from __future__ import annotations

import itertools
from collections import Counter

from app.catalog import load_sets
from app.duplicates import same_equipment


def optimize(
    pieces: list[dict],
    targets: list[dict],
    weapon_slots: int = 2,
    armor_slots: int = 2,
    accessory_slots: int = 0,
    attack_type: str = "any",
    baseline: dict | None = None,
    locked_ids: list[str] | None = None,
    set_ids: list[str] | None = None,
    two_combinations: bool = False,
) -> dict:
    found = _optimize_one(
        pieces,
        targets,
        weapon_slots=weapon_slots,
        armor_slots=armor_slots,
        accessory_slots=accessory_slots,
        attack_type=attack_type,
        baseline=baseline,
        locked_ids=locked_ids,
        set_ids=set_ids,
    )
    if not two_combinations or not found["loadouts"]:
        return found
    used = found["loadouts"][0]["pieces"]
    remaining = [piece for piece in pieces if not _used_in(piece, used)]
    held = [item for item in (locked_ids or []) if any(item == piece["id"] for piece in remaining)]
    second = _optimize_one(
        remaining,
        targets,
        weapon_slots=weapon_slots,
        armor_slots=armor_slots,
        accessory_slots=accessory_slots,
        attack_type=attack_type,
        baseline=baseline,
        locked_ids=held,
        set_ids=set_ids,
    )
    loadouts = found["loadouts"][:1]
    if second["loadouts"]:
        loadouts.append(second["loadouts"][0])
    return {
        "search": found["search"],
        "considered": found["considered"] + second["considered"],
        "loadouts": loadouts,
        "two_combinations": True,
    }


def _optimize_one(
    pieces: list[dict],
    targets: list[dict],
    weapon_slots: int = 2,
    armor_slots: int = 2,
    accessory_slots: int = 0,
    attack_type: str = "any",
    baseline: dict | None = None,
    locked_ids: list[str] | None = None,
    set_ids: list[str] | None = None,
) -> dict:
    if weapon_slots < 0 or armor_slots < 0 or accessory_slots < 0:
        raise ValueError("slot counts cannot be negative")
    if weapon_slots + armor_slots + accessory_slots == 0:
        raise ValueError("choose at least one slot")
    targets = [target for target in targets if target.get("stat")]
    if not targets:
        raise ValueError("add at least one stat priority")
    baseline = {key: float(value) for key, value in (baseline or {}).items() if _number(value)}
    locked = set(locked_ids or [])
    usable = [piece for piece in pieces if piece["id"] not in locked and _allowed(piece, attack_type)]
    forced = [piece for piece in pieces if piece["id"] in locked]
    missing = locked - {piece["id"] for piece in forced}
    if missing:
        raise ValueError("a locked piece is not in the inventory")

    pools = {
        "weapon": [piece for piece in usable if piece["slot"] == "weapon"],
        "armor": [piece for piece in usable if piece["slot"] == "armor"],
        "accessory": [piece for piece in usable if piece["slot"] == "accessory"],
    }
    forced_by = {slot: [piece for piece in forced if piece["slot"] == slot] for slot in pools}
    for slot, count in (("weapon", weapon_slots), ("armor", armor_slots), ("accessory", accessory_slots)):
        if len(forced_by[slot]) > count:
            raise ValueError(f"more locked {slot}s than slots")
    plan = {
        "weapon": max(0, weapon_slots - len(forced_by["weapon"])),
        "armor": max(0, armor_slots - len(forced_by["armor"])),
        "accessory": max(0, accessory_slots - len(forced_by["accessory"])),
    }
    sets = load_sets()
    wanted = [item for item in (set_ids or []) if item][:2]
    search = "exact"
    for _ in range(6):
        if _fits(pools, plan):
            break
        pools = {slot: _shortlist(pools[slot], targets, plan[slot], wanted) for slot in pools}
        search = "shortlist"
    else:
        search = "capped"
        pools = {slot: _shortlist(pools[slot], targets, plan[slot], wanted)[: max(8, plan[slot] * 3)] for slot in pools}
    options = pools

    considered = 0
    ranked: list[tuple] = []
    groups = [_combos(options[slot], plan[slot]) for slot in ("weapon", "armor", "accessory")]
    for weapons, armors, accessories in itertools.product(*groups):
        chosen = list(weapons) + list(armors) + list(accessories)
        chosen += forced
        considered += 1
        if _reuses_equipment(chosen) or not _matches_sets(chosen, wanted):
            continue
        totals = _gear_totals(chosen, sets)
        combined = {stat: totals.get(stat, 0) + baseline.get(stat, 0) for stat in set(totals) | set(baseline)}
        ranked.append((_rank(combined, targets), tuple(piece["id"] for piece in chosen), chosen, totals, combined))
    ranked.sort(key=lambda item: item[0], reverse=True)
    unique = []
    seen = set()
    for _, key, chosen, totals, combined in ranked:
        if key in seen:
            continue
        seen.add(key)
        unique.append(_describe(chosen, totals, combined, targets, sets))
        if len(unique) == 5:
            break
    return {"search": search, "considered": considered, "loadouts": unique}


def _used_in(piece: dict, used: list[dict]) -> bool:
    """A piece already chosen, including a second copy of that same item."""
    return any(piece.get("id") == other.get("id") or same_equipment(piece, other) for other in used)


def _reuses_equipment(pieces: list[dict]) -> bool:
    """The same piece cannot fill two slots."""
    for index, piece in enumerate(pieces):
        for other in pieces[index + 1 :]:
            if same_equipment(piece, other):
                return True
    return False


def _allowed(piece: dict, attack_type: str) -> bool:
    if piece["slot"] != "weapon" or attack_type in ("", "any"):
        return True
    kind = piece.get("attack_type") or ""
    return kind in ("", attack_type)


def _fits(pools: dict, plan: dict) -> bool:
    total = 1
    for slot, count in plan.items():
        total *= _combo_count(len(pools[slot]), count)
        if total > 400_000:
            return False
    return True


def _combo_count(population: int, slots: int) -> int:
    if slots == 0:
        return 1
    if population < slots:
        return 0
    value = 1
    for index in range(slots):
        value = value * (population - index) // (index + 1)
    return value


def _combos(pieces: list[dict], slots: int):
    if slots == 0:
        return [()]
    if len(pieces) < slots:
        return []
    return itertools.combinations(pieces, slots)


def _matches_sets(pieces: list[dict], wanted: list[str]) -> bool:
    """Same set twice means its 4-piece effect. Two different sets mean both 2-piece effects."""
    if not wanted:
        return True
    counts: Counter[str] = Counter(
        piece.get("set_id") or "" for piece in pieces if piece["slot"] != "accessory" and piece.get("set_id")
    )
    if len(wanted) == 1:
        return counts[wanted[0]] >= 2
    if wanted[0] == wanted[1]:
        return counts[wanted[0]] >= 4
    return counts[wanted[0]] >= 2 and counts[wanted[1]] >= 2


def _shortlist(pieces: list[dict], targets: list[dict], slots: int, wanted: list[str] | None = None) -> list[dict]:
    if slots <= 0 or len(pieces) <= max(8, slots * 4):
        return pieces
    weights = {target["stat"]: 1000 ** (len(targets) - index) for index, target in enumerate(targets)}

    def score(piece: dict) -> float:
        return sum(line["value"] * weights.get(line.get("stat") or "", 0) for line in piece.get("lines") or [])

    by_set: dict[str, list[dict]] = {}
    for piece in pieces:
        by_set.setdefault(piece.get("set_id") or "", []).append(piece)
    kept: dict[str, dict] = {}
    per_set = max(slots + 2, 4)
    for group in by_set.values():
        ordered = sorted(group, key=score, reverse=True)
        for piece in ordered[:per_set]:
            kept[piece["id"]] = piece
        for target in targets:
            stat_ordered = sorted(group, key=lambda piece: _stat(piece, target["stat"]), reverse=True)
            for piece in stat_ordered[:2]:
                if _stat(piece, target["stat"]) > 0:
                    kept[piece["id"]] = piece
    for set_id in dict.fromkeys(wanted or []):
        group = [piece for piece in pieces if piece.get("set_id") == set_id]
        need = 4 if (wanted or []).count(set_id) >= 2 else 2
        for piece in sorted(group, key=score, reverse=True)[: max(need + 2, per_set)]:
            kept[piece["id"]] = piece
    return list(kept.values())


def _stat(piece: dict, stat: str) -> float:
    return sum(line["value"] for line in piece.get("lines") or [] if line.get("stat") == stat)


def _gear_totals(pieces: list[dict], sets: dict) -> dict[str, float]:
    totals: dict[str, float] = {}
    counts: Counter[str] = Counter()
    for piece in pieces:
        if piece["slot"] != "accessory" and piece.get("set_id"):
            counts[piece["set_id"]] += 1
        for line in piece.get("lines") or []:
            stat = line.get("stat")
            if not stat:
                continue
            totals[stat] = totals.get(stat, 0) + float(line["value"])
    for stat, value in _set_bonus(counts, sets).items():
        totals[stat] = totals.get(stat, 0) + value
    return totals


def _set_bonus(counts: Counter, sets: dict) -> dict[str, float]:
    bonus: dict[str, float] = {}
    for set_id, count in counts.items():
        spec = sets.get(set_id)
        if not spec or count < 2:
            continue
        block = spec["four"] if count >= 4 else spec["two"]
        for stat, value in block.items():
            bonus[stat] = bonus.get(stat, 0.0) + float(value)
    return bonus


def _rank(combined: dict[str, float], targets: list[dict]) -> tuple:
    """Rank floors first, then the sum of every "as high as possible" stat.

    The sum is what makes a loadout win. Per-stat values only break a tie, in
    priority order, so two equal totals still prefer the stat listed higher.
    """
    flags = []
    gaps = []
    high = 0.0
    order = []
    for target in targets:
        value = float(combined.get(target["stat"], 0))
        minimum = float(target.get("minimum") or 0)
        met = value + 1e-6 >= minimum
        flags.append(1 if met else 0)
        gaps.append(0.0 if met else value - minimum)
        if target.get("mode") == "maximize":
            high += value
        order.append(value)
    return (tuple(flags), tuple(gaps), high, tuple(order))


def _describe(pieces, totals, combined, targets, sets) -> dict:
    counts = Counter(piece.get("set_id") or "" for piece in pieces if piece["slot"] != "accessory" and piece.get("set_id"))
    active = []
    for set_id, count in sorted(counts.items()):
        if count < 2 or set_id not in sets:
            continue
        tier = 4 if count >= 4 else 2
        block = sets[set_id]["four"] if tier == 4 else sets[set_id]["two"]
        active.append({"set_id": set_id, "name": sets[set_id]["name"], "count": count, "tier": tier, "bonus": block})
    report = []
    for target in targets:
        value = float(combined.get(target["stat"], 0))
        minimum = float(target.get("minimum") or 0)
        report.append(
            {
                "stat": target["stat"],
                "mode": target.get("mode") or "minimum",
                "minimum": minimum,
                "value": round(value, 2),
                "met": value + 1e-6 >= minimum,
                "gap": round(value - minimum, 2),
            }
        )
    return {
        "pieces": pieces,
        "totals": {key: round(value, 2) for key, value in sorted(totals.items())},
        "combined": {key: round(value, 2) for key, value in sorted(combined.items()) if value},
        "sets": active,
        "targets": report,
    }


def _number(value) -> bool:
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True
