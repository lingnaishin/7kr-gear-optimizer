"""Explain one screenshot without saving it, so a card can be checked by eye."""

from __future__ import annotations

import base64
import uuid

import cv2
import numpy as np

from app.catalog import attack_kind
from app.detect import _main_stat_bars, find_cards, inventory_frame, inventory_tab
from app.digits import read_bright
from app.icon_match import match_icon
from app.outline import box_layout, slot_crop, slot_names, slot_rect, slot_view, trim_to_outline
from app.read_card import _read_outlined
from app.sets import identify_badge

_SUB_ICONS = {"l1_icon", "r1_icon", "l2_icon", "r2_icon"}
_samples: dict[str, np.ndarray] = {}
_last: np.ndarray | None = None
_last_slot = ""
# The last read, kept so Add can save these cards without reading the picture again.
_pending: list[dict] = []


def remember(image: np.ndarray) -> str:
    token = uuid.uuid4().hex
    _samples[token] = image.copy()
    if len(_samples) > 400:
        _samples.pop(next(iter(_samples)))
    return token


def sample(token: str) -> np.ndarray | None:
    image = _samples.get(token)
    return None if image is None else image.copy()


def pending_cards() -> list[dict]:
    return list(_pending)


def stage_pending(cards: list[dict]) -> None:
    _pending.clear()
    _pending.extend(cards)


def describe_image(image: np.ndarray, slot: str = "") -> dict:
    global _last, _last_slot
    _pending.clear()
    _last = image.copy()
    tab = inventory_tab(image)
    # A highlighted inventory tab wins. A pasted card with no tab uses the
    # button the user picked. Armor layout never runs on a weapon page.
    chosen = tab if tab in ("weapon", "armor", "accessory") else slot if slot in ("weapon", "armor", "accessory") else ""
    _last_slot = chosen
    annotated = image.copy()
    interior, box = trim_to_outline(image)
    cards = []
    if interior is not None and box is not None:
        x, y, width, height = box
        _box(annotated, x, y, width, height)
        explained = _explain(interior, "outline", chosen)
        explained["index"] = 0
        _pending[-1]["index"] = 0
        cards.append(explained)
    else:
        found = find_cards(image)
        if not found and _main_stat_bars(image):
            found = [{"rect": (0, 0, image.shape[1], image.shape[0]), "image": image}]
        for index, card in enumerate(found):
            x, y, width, height = card["rect"]
            if card["image"] is not image:
                _box(annotated, x, y, width, height)
            explained = _explain(card["image"], "grid" if card["image"] is not image else "outline", chosen)
            explained["index"] = index
            _pending[-1]["index"] = index
            if card["image"] is image:
                _draw_slots(annotated, chosen)
            cards.append(explained)
    if tab:
        for card in cards:
            card["slot"] = tab
    elif chosen:
        for card in cards:
            card["slot"] = chosen
    return {
        "source": cards[0]["source"] if cards else "none",
        "count": len(cards),
        "annotated": _jpeg(annotated),
        "cards": cards,
        "boxes": box_layout(chosen),
        "inventory": inventory_frame(),
        "gear_slot": tab,
    }


def reread() -> dict | None:
    """Read the last pasted screenshot again after a box has moved."""
    if _last is None:
        return None
    return describe_image(_last, _last_slot)


def _explain(card: np.ndarray, source: str, gear_slot: str = "") -> dict:
    framed = slot_view(card)
    parsed = _read_outlined(framed, gear_slot)
    slots = []
    for name in slot_names(gear_slot):
        crop = slot_crop(framed, name)
        text, score = "", 0.0
        stat = ""
        if name.endswith("_num"):
            text, score = read_bright(crop)
        elif name == "enhance":
            text, score = read_bright(_green(crop))
        elif name.endswith("_icon"):
            _template, stat, score = match_icon(crop)
            if name in _SUB_ICONS and stat in {"atk", "atk_flat", "atk_pct"}:
                stat = "all_atk"
        elif name == "badge":
            stat = identify_badge(crop)
        slot = {
            "name": name,
            "text": text,
            "stat": stat,
            "score": round(float(score), 3),
            "image": _jpeg(crop),
        }
        if name.endswith("_icon") and crop.size:
            slot["kind"] = "stat"
            if name in _SUB_ICONS:
                slot["role"] = "sub"
            elif name == "main_icon":
                slot["role"] = "main"
            else:
                slot["role"] = "base"
            slot["token"] = remember(crop)
        elif name == "badge" and crop.size:
            slot["kind"] = "set"
            slot["token"] = remember(crop)
        elif (name.endswith("_num") or name == "enhance") and crop.size:
            slot["kind"] = "number"
            remembered = _green(crop) if name == "enhance" else crop
            slot["token"] = remember(remembered)
        slots.append(slot)
    preview = framed.copy()
    _draw_slots(preview, gear_slot)
    lines = []
    for line in parsed["lines"]:
        if line.get("value") is None and not line.get("text"):
            continue
        icon = line.get("icon")
        stat = line.get("stat") or ""
        if not stat and isinstance(icon, np.ndarray) and icon.size:
            stat = match_icon(icon)[1]
        item = {
            "kind": line["kind"],
            "place": line.get("place") or "",
            "value": line.get("value"),
            "unit": line.get("unit") or "",
            "text": line.get("text") or "",
            "stat": stat,
            "score": line.get("score") or 0,
        }
        if isinstance(icon, np.ndarray) and icon.size:
            item["token"] = remember(icon)
            item["icon"] = _jpeg(icon)
            item["role"] = line["kind"] if line["kind"] in ("base", "main", "sub") else "base"
        lines.append(item)
    set_id = parsed.get("set_id") or ""
    set_token = ""
    badge = _badge_crop(card, source)
    if badge is not None and badge.size:
        set_token = remember(badge)
    _pending.append(
        {
            "index": len(_pending),
            "image": framed.copy(),
            "art_id": parsed.get("art_id") or "",
            "artwork": parsed.get("artwork"),
            "set_id": set_id,
            "attack_type": parsed.get("attack_type") or "",
            "stars": parsed.get("stars") or 0,
            "enhance": parsed.get("enhance"),
            "review": bool(parsed.get("review")),
            "lines": _pending_lines(parsed.get("lines") or [], lines),
        }
    )
    return {
        "source": source,
        "slot": _gear_slot(parsed),
        "set_id": set_id,
        "set_token": set_token,
        "attack_type": parsed.get("attack_type") or "",
        "stars": parsed.get("stars") or 0,
        "enhance": parsed.get("enhance"),
        "review": bool(parsed.get("review")),
        "preview": _jpeg(preview),
        "lines": lines,
        "slots": slots,
    }


def _pending_lines(sources: list[dict], shown: list[dict]) -> list[dict]:
    """Pair each shown line with the icon crop from that same read."""
    used: set[int] = set()
    stored = []
    for item in shown:
        source = None
        for index, candidate in enumerate(sources):
            if index in used:
                continue
            same_place = (candidate.get("place") or "") == (item.get("place") or "")
            same_kind = (candidate.get("kind") or "") == (item.get("kind") or "")
            if same_place and same_kind:
                source = candidate
                used.add(index)
                break
        stored.append(
            {
                "kind": item.get("kind") or "",
                "place": item.get("place") or "",
                "value": item.get("value"),
                "unit": item.get("unit") or "",
                "text": item.get("text") or "",
                "stat": item.get("stat") or "",
                "token": item.get("token") or "",
                "icon": None if source is None else source.get("icon"),
                "icon_id": "" if source is None else source.get("icon_id") or "",
            }
        )
    return stored


def _gear_slot(parsed: dict) -> str:
    """A physical or magic attack line means the card is a weapon."""
    if parsed.get("attack_type") in ("physical", "magic"):
        return "weapon"
    for line in parsed.get("lines") or []:
        if line.get("kind") == "base" and attack_kind(line.get("stat") or ""):
            return "weapon"
    return ""


def _badge_crop(card: np.ndarray, source: str) -> np.ndarray | None:
    return slot_crop(slot_view(card), "badge")


def _draw_slots(card: np.ndarray, slot: str = "") -> None:
    thickness = max(1, int(round(card.shape[0] / 28)))
    for name in slot_names(slot):
        x, y, box_w, box_h = slot_rect(card, name)
        color = (80, 200, 120) if "num" in name or name == "enhance" else (220, 170, 70)
        cv2.rectangle(card, (x, y), (x + box_w, y + box_h), color, thickness)


def _green(region: np.ndarray) -> np.ndarray:
    if region is None or region.size == 0:
        return region
    hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array((35, 60, 80)), np.array((95, 255, 255)))
    painted = np.zeros_like(region)
    painted[mask > 0] = (255, 255, 255)
    return painted


def _box(image: np.ndarray, x: int, y: int, width: int, height: int) -> None:
    """A stroke thick enough to stay visible when a full screenshot is scaled down."""
    thickness = max(2, int(round(min(image.shape[:2]) / 140)))
    cv2.rectangle(image, (x, y), (x + width, y + height), (80, 255, 120), thickness)


def _jpeg(image: np.ndarray) -> str:
    if image is None or image.size == 0:
        return ""
    ok, encoded = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    if not ok:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(encoded.tobytes()).decode("ascii")
