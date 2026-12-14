"""Save every equipment card in one pasted screenshot."""

from __future__ import annotations

import base64

import cv2
import numpy as np

from app.db import Store, fingerprint
from app.debug_read import pending_cards
from app.detect import find_cards, inventory_tab
from app.read_card import read_card


def save_confirmed(store: Store, slot: str, cards: list[dict]) -> dict:
    """Save the cards already shown on the add page. Does not read the image again."""
    if slot not in ("weapon", "armor", "accessory"):
        raise ValueError("Choose Weapons, Armor, or Accessories.")
    pending = {card["index"]: card for card in pending_cards()}
    prepared = []
    for card in cards:
        stash = pending.get(card["index"])
        if stash is None:
            raise ValueError("Read the screenshot again, then add these cards.")
        parsed = _merge_confirmed(stash, card)
        image = stash["image"]
        prepared.append((fingerprint(image), _signature(parsed), parsed, image))
    groups: dict[tuple, dict] = {}
    order: list[tuple] = []
    for token, signature, parsed, image in prepared:
        key = (token, signature)
        if key not in groups:
            groups[key] = {"parsed": parsed, "image": image, "count": 0}
            order.append(key)
        groups[key]["count"] += 1
    added = 0
    duplicates = 0
    for key in order:
        group = groups[key]
        result = store.ingest(slot, group["parsed"], group["image"], quantity=group["count"])
        if result["status"] == "added":
            added += 1
        else:
            duplicates += 1
    return {"added": added, "duplicates": duplicates, "cards": len(order), "slot": slot}


def _merge_confirmed(stash: dict, card: dict) -> dict:
    by_token = {line["token"]: line for line in card.get("lines") or [] if line.get("token")}
    by_place = {line["place"]: line for line in card.get("lines") or [] if line.get("place")}
    lines = []
    for source in stash.get("lines") or []:
        line = {
            "kind": source.get("kind") or "sub",
            "place": source.get("place") or "",
            "value": source.get("value"),
            "unit": source.get("unit") or "",
            "text": source.get("text") or "",
            "stat": source.get("stat") or "",
            "icon": source.get("icon"),
            "icon_id": source.get("icon_id") or "",
        }
        token = source.get("token") or ""
        override = by_token.get(token) if token else None
        if override is None and line["place"]:
            override = by_place.get(line["place"])
        if override:
            if "stat" in override:
                line["stat"] = override.get("stat") or ""
            if override.get("value") is not None:
                line["value"] = override.get("value")
                line["unit"] = "%" if override.get("unit") == "%" else ""
                if override.get("text"):
                    line["text"] = override["text"]
        lines.append(line)
    enhance = card["enhance"] if "enhance" in card else stash.get("enhance")
    return {
        "art_id": stash.get("art_id") or "",
        "artwork": stash.get("artwork"),
        "set_id": card.get("set_id") if "set_id" in card else (stash.get("set_id") or ""),
        "attack_type": card.get("attack_type") or stash.get("attack_type") or "",
        "stars": card.get("stars") if card.get("stars") is not None else (stash.get("stars") or 0),
        "enhance": enhance,
        "review": bool(stash.get("review")),
        "lines": lines,
    }


def _signature(parsed: dict) -> tuple:
    rows = []
    for line in parsed.get("lines") or []:
        rows.append(
            (
                line.get("kind") or "",
                line.get("place") or "",
                line.get("stat") or "",
                line.get("value"),
                "%" if line.get("unit") == "%" else "",
            )
        )
    return (parsed.get("set_id") or "", parsed.get("attack_type") or "", parsed.get("enhance"), tuple(rows))


def record_screenshot(store: Store, image: np.ndarray, slot: str, skip: set[int] | None = None) -> dict:
    found = inventory_tab(image)
    if found:
        slot = found
    if slot not in ("weapon", "armor", "accessory"):
        raise ValueError("Choose Weapons, Armor, or Accessories.")
    added = 0
    duplicates = 0
    recent: list[dict] = []
    left_out = skip or set()
    cards = [
        card
        for index, card in enumerate(find_cards(image))
        if index not in left_out and card["image"].shape[0] > 20
    ]
    groups: dict[str, list] = {}
    parsed_by: dict[str, dict] = {}
    for card in cards:
        parsed = read_card(card["image"], slot)
        if parsed["stars"] < 1:
            continue
        token = fingerprint(card["image"])
        groups.setdefault(token, []).append(card["image"])
        parsed_by[token] = parsed
    for token, images in groups.items():
        parsed = parsed_by[token]
        result = store.ingest(slot, parsed, images[0], quantity=len(images))
        if result["status"] == "added":
            added += 1
            recent.insert(0, {"id": result["id"], "preview": _jpeg(images[0]), "lines": _brief(parsed)})
        else:
            duplicates += 1
    return {"added": added, "duplicates": duplicates, "cards": len(groups), "recent": recent[:8], "slot": slot}


def _jpeg(image: np.ndarray) -> str:
    ok, encoded = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    if not ok:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(encoded.tobytes()).decode("ascii")


def _brief(parsed: dict) -> str:
    parts = [f"+{parsed['enhance']}" if parsed.get("enhance") is not None else "+?", f"{parsed['stars']}★"]
    for line in parsed["lines"][:4]:
        if line.get("value") is None:
            continue
        unit = line.get("unit") or ""
        parts.append(f"{line['value']:g}{unit}")
    return " ".join(parts)
