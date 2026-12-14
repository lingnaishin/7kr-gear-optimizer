"""Decide when two records are the same piece of equipment.

The same piece means all of these agree, in order:
the set, the equipment type, the main stat, then substat lines 1 through 4.
Base stats are not part of that check. A missing line only matches another
missing line.
"""

from __future__ import annotations

from app.catalog import SPLIT_STATS

# Substat lines on the card, left to right, then the lower row.
SUB_LINES = ("l1", "r1", "l2", "r2")


def normalize_stat(kind: str, stat: str, unit: str) -> str:
    """Use the same stat id the inventory shows for this slot."""
    stat = (stat or "").strip()
    if not stat:
        return ""
    if stat in SPLIT_STATS:
        percent, flat = SPLIT_STATS[stat]
        stat = percent if unit == "%" else flat
    if (kind or "") == "sub" and stat in {"atk_flat", "atk_pct"}:
        stat = "all_atk_pct" if stat == "atk_pct" else "all_atk_flat"
    return stat


def has_compared_stats(piece: dict) -> bool:
    """A set and type alone are not enough to call two cards the same piece."""
    if _main(piece) is not None:
        return True
    return any(line is not None for line in _subs(piece))


def same_equipment(left: dict, right: dict) -> bool:
    """True when set, equipment type, main stat, and all four substats match."""
    if left.get("id") and left.get("id") == right.get("id"):
        return True
    if not has_compared_stats(left) or not has_compared_stats(right):
        return False
    if _set_id(left) != _set_id(right):
        return False
    if (left.get("slot") or "") != (right.get("slot") or ""):
        return False
    if not _line_matches(_main(left), _main(right)):
        return False
    return all(_line_matches(slot, other) for slot, other in zip(_subs(left), _subs(right)))


def _set_id(piece: dict) -> str:
    return (piece.get("set_id") or "").strip()


def _main(piece: dict) -> dict | None:
    lines = [line for line in piece.get("lines") or [] if _has_value(line)]
    for line in lines:
        if line.get("place") == "main":
            return line
    for line in lines:
        if (line.get("kind") or "") == "main":
            return line
    return None


def _subs(piece: dict) -> list[dict | None]:
    """Four substat lines. Empty positions stay empty so each line is checked."""
    placed: dict[str, dict] = {}
    ordered: list[dict] = []
    for line in piece.get("lines") or []:
        if not _has_value(line):
            continue
        place = str(line.get("place") or "")
        if place in SUB_LINES and place not in placed:
            placed[place] = line
        elif (line.get("kind") or "") == "sub":
            ordered.append(line)
    if placed:
        return [placed.get(place) for place in SUB_LINES]
    rows: list[dict | None] = list(ordered[:4])
    rows.extend([None] * (4 - len(rows)))
    return rows


def _has_value(line: dict) -> bool:
    return line.get("value") is not None and _value(line.get("value")) is not None


def _line_matches(left: dict | None, right: dict | None) -> bool:
    if left is None or right is None:
        return left is None and right is None
    if _unit(left) != _unit(right):
        return False
    if _value(left.get("value")) != _value(right.get("value")):
        return False
    stat_left = normalize_stat(left.get("kind") or "", left.get("stat") or "", _unit(left))
    stat_right = normalize_stat(right.get("kind") or "", right.get("stat") or "", _unit(right))
    if stat_left and stat_right:
        return stat_left == stat_right
    icon_left = (left.get("icon_id") or "").strip()
    icon_right = (right.get("icon_id") or "").strip()
    return bool(icon_left and icon_right and icon_left == icon_right)


def _unit(line: dict) -> str:
    return "%" if line.get("unit") == "%" else ""


def _value(value) -> float | None:
    try:
        return round(float(value), 4)
    except (TypeError, ValueError):
        return None
