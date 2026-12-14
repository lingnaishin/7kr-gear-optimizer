"""Turn one inventory card image into stars, enhancement, and stat lines.

Stat names are icons. Numbers are read by matching the game font. Each line
keeps its icon image so a label learned once applies to every later piece.
"""

from __future__ import annotations

import hashlib

import cv2
import numpy as np

from app.catalog import attack_kind
from app.digits import read_bright, read_glyphs
from app.icon_match import match_icon
from app.outline import slot_crop, slot_view
from app.sets import identify_badge, identify_set

_MIN_SCORE = 0.62


def read_card(card: np.ndarray, slot: str = "") -> dict:
    """Read one card with the same frame and box positions as the debug page.

    slot is "armor" only when this piece is armor. That adds the defense and
    HP row above the main stat. Weapons keep the single attack line.

    Inventory crops touch the screenshot edges, so the margin trim misses them
    and the old panel reader used to ignore the saved box nudges. Framing the
    card the way debug does keeps those nudges on the add-equipment scan.
    """
    framed = slot_view(card)
    if framed is not card:
        parsed = _read_outlined(framed, slot)
        parsed["outlined"] = True
        return parsed
    parsed = _read_legacy(card, slot)
    parsed["outlined"] = False
    return parsed


def _armor_pair_present(card: np.ndarray) -> bool:
    """Armor puts defense and HP on the top row. A weapon leaves that right icon empty."""
    text, _score = read_bright(slot_crop(card, "base_l_num"))
    value, _unit = _parse(text)
    if value is not None:
        return True
    icon = slot_crop(card, "base_r_icon")
    if icon is None or icon.size == 0:
        return False
    gray = cv2.cvtColor(icon, cv2.COLOR_BGR2GRAY) if icon.ndim == 3 else icon
    return int((gray > 185).sum()) >= 12


def _stat_rows(innate: bool) -> tuple[tuple[str, str, str], ...]:
    """Armor has defense and HP before the main stat. Weapons keep one attack line."""
    if innate:
        head = (
            ("base", "base_icon", "base_l_num"),
            ("base", "base_r_icon", "base_num"),
        )
    else:
        head = (("base", "base_icon", "base_num"),)
    return head + (
        ("main", "main_icon", "main_num"),
        ("sub", "l1_icon", "l1_num"),
        ("sub", "r1_icon", "r1_num"),
        ("sub", "l2_icon", "l2_num"),
        ("sub", "r2_icon", "r2_num"),
    )


def _read_outlined(card: np.ndarray, slot: str = "") -> dict:
    """Read a card whose frame has already been removed."""
    height, width = card.shape[:2]
    artwork = card[int(height * 0.08) : int(height * 0.62), int(width * 0.04) : int(width * 0.34)]
    if artwork.size == 0:
        artwork = card
    lines = []
    attack_type = ""
    innate = slot == "armor" and _armor_pair_present(card)
    for kind, icon_name, num_name in _stat_rows(innate):
        icon = slot_crop(card, icon_name)
        text, score = read_bright(slot_crop(card, num_name))
        value, unit = _parse(text)
        template, stat, _icon_score = match_icon(icon)
        if kind == "sub" and stat in {"atk", "atk_flat", "atk_pct"}:
            stat = "all_atk"
        if kind == "base" and not innate:
            found = attack_kind(stat, template)
            if found:
                attack_type = found
        if value is None and not text:
            continue
        icon_image = icon if icon.size else np.zeros((8, 8, 3), np.uint8)
        lines.append(
            {
                "kind": kind,
                "place": icon_name.removesuffix("_icon"),
                "value": value,
                "unit": unit,
                "text": text,
                "score": round(score, 3),
                "stat": stat,
                "icon": icon_image,
                "icon_id": image_id(icon_image),
            }
        )
    values = [line for line in lines if line["value"] is not None]
    enhance = _read_enhance_slot(slot_crop(card, "enhance"))
    return {
        "stars": _count_stars(card),
        "enhance": enhance,
        "artwork": artwork,
        "art_id": image_id(artwork),
        "set_id": identify_badge(slot_crop(card, "badge")) or identify_set(card),
        "attack_type": attack_type,
        "lines": lines,
        "image_hash": image_id(card),
        "review": enhance is None or len(values) < 4 or any(not line.get("stat") for line in values),
    }


def _read_enhance_slot(region: np.ndarray) -> int | None:
    if region is None or region.size == 0:
        return None
    hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
    green = cv2.inRange(hsv, np.array((35, 60, 80)), np.array((95, 255, 255)))
    if int(green.sum() / 255) < 6:
        return 0
    painted = np.zeros_like(region)
    painted[green > 0] = (255, 255, 255)
    text, score = read_bright(painted)
    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits or score < 0.5:
        return None
    value = int(digits)
    return value if value <= 15 else None


def _read_legacy(card: np.ndarray, slot: str = "") -> dict:
    height, width = card.shape[:2]
    purple = _purple_span(card)
    stars = _count_stars(card)
    enhance = _read_enhance(card)
    artwork = card[int(height * 0.08) : int(height * 0.62), int(width * 0.04) : int(width * 0.34)]
    if artwork.size == 0:
        artwork = card
    lines = _read_lines(card, purple)
    if slot == "armor":
        _mark_armor_bases(lines)
    values = [line for line in lines if line["value"] is not None]
    review = enhance is None or len(values) < 3
    return {
        "stars": stars,
        "enhance": enhance,
        "artwork": artwork,
        "art_id": image_id(artwork),
        "set_id": identify_set(card),
        "lines": lines,
        "image_hash": image_id(card),
        "review": review,
    }


def _mark_armor_bases(lines: list[dict]) -> None:
    """The first two base lines on armor are defense, then HP."""
    seen = 0
    for line in lines:
        if line.get("kind") != "base":
            continue
        if seen == 0:
            line["place"] = "base"
        elif seen == 1:
            line["place"] = "base_r"
        seen += 1


def image_id(image: np.ndarray) -> str:
    canvas = cv2.resize(image, (32, 32), interpolation=cv2.INTER_AREA)
    quantized = (canvas // 16).astype(np.uint8)
    return hashlib.sha1(quantized.tobytes()).hexdigest()[:16]


def _read_lines(card: np.ndarray, purple: tuple[int, int] | None) -> list[dict]:
    height, width = card.shape[:2]
    panel_x = int(width * 0.36)
    panel = card[:, panel_x:]
    pieces = _panel_pieces(panel)
    if not pieces:
        return []
    rows: list[list[dict]] = []
    for piece in sorted(pieces, key=lambda item: item["y"]):
        if not rows or abs(piece["y"] - rows[-1][0]["y"]) > max(6, piece["h"] * 0.8):
            rows.append([piece])
        else:
            rows[-1].append(piece)
    lines = []
    for row in rows:
        row.sort(key=lambda item: item["x"])
        kind = _kind(row, purple)
        icon = None
        chars = ""
        score = 0.0
        count = 0

        def flush():
            nonlocal chars, score, count, icon
            if not chars:
                icon = None
                return
            value, unit = _parse(chars)
            if value is None:
                chars, score, count = "", 0.0, 0
                return
            icon_image = icon["image"] if icon else np.zeros((8, 8, 3), np.uint8)
            lines.append(
                {
                    "kind": kind,
                    "value": value,
                    "unit": unit,
                    "text": chars,
                    "score": round(score / max(count, 1), 3),
                    "icon": icon_image,
                    "icon_id": image_id(icon_image),
                }
            )
            chars, score, count = "", 0.0, 0

        for piece in row:
            if piece["role"] == "icon":
                flush()
                icon = piece
                continue
            chars += piece["text"]
            score += piece["score"]
            count += 1
            if piece["text"].endswith("%"):
                flush()
                icon = None
        flush()
    return lines


def _parse(text: str) -> tuple[float | None, str]:
    unit = "%" if "%" in text else ""
    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits:
        return None, ""
    return float(digits), unit


def _panel_pieces(panel: np.ndarray) -> list[dict]:
    gray = cv2.cvtColor(panel, cv2.COLOR_BGR2GRAY)
    mask = (gray > 150).astype(np.uint8)
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    pieces = []
    for index in range(1, count):
        x, y, w, h, area = (int(v) for v in stats[index])
        if area < 6 or h < 4 or w > panel.shape[1] * 0.7:
            continue
        crop = panel[y : y + h, x : x + w]
        gray_crop = gray[y : y + h, x : x + w]
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        # Only the bright core counts. Purple behind a white number must not
        # make the number look like a colored icon.
        core = gray_crop > 200
        colorful = bool(core.sum() >= 4) and float(hsv[:, :, 1][core].mean()) > 80
        text, score = ("", 0.0) if colorful else read_glyphs(crop)
        if text and score >= _MIN_SCORE:
            pieces.append({"role": "text", "text": text, "score": score, "x": x, "y": y + h / 2, "h": h, "image": crop})
            continue
        if 0.55 <= w / max(h, 1) <= 1.7 and min(w, h) >= 5:
            pieces.append({"role": "icon", "text": "", "score": 0, "x": x, "y": y + h / 2, "h": h, "image": crop})
    return pieces


def _kind(row: list[dict], purple: tuple[int, int] | None) -> str:
    center = float(np.mean([piece["y"] for piece in row]))
    if purple is None:
        return "sub"
    top, bottom = purple
    if center < top - 1:
        return "base"
    if center <= bottom + 2:
        return "main"
    return "sub"


def _purple_span(card: np.ndarray) -> tuple[int, int] | None:
    height, width = card.shape[:2]
    hsv = cv2.cvtColor(card, cv2.COLOR_BGR2HSV)
    panel = hsv[:, int(width * 0.45) :]
    mask = cv2.inRange(panel, np.array((118, 70, 80)), np.array((148, 255, 255)))
    counts = (mask > 0).sum(axis=1)
    if int(counts.max()) < 8:
        return None
    hot = np.where(counts >= counts.max() * 0.55)[0]
    best = (int(hot[0]), int(hot[0]))
    start = prev = int(hot[0])
    for raw in list(hot[1:]) + [int(hot[-1]) + 99]:
        y = int(raw)
        if y > prev + 2:
            if prev - start > best[1] - best[0]:
                best = (start, prev)
            start = y
        prev = y
    return best


def _count_stars(card: np.ndarray) -> int:
    width = card.shape[1]
    hsv = cv2.cvtColor(card, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array((12, 70, 120)), np.array((45, 255, 255)))
    left = mask[:, : int(width * 0.46)]
    if left.size == 0:
        return 0
    # The enhance badge is gold too. Stars are the lowest band of gold on the portrait.
    rows = (left > 0).sum(axis=1)
    if int(rows.max()) < 4:
        return 0
    hot = np.where(rows >= max(4, int(rows.max() * 0.35)))[0]
    end = int(hot[-1])
    start = end
    for raw in hot[::-1]:
        y = int(raw)
        if end - y > 4:
            break
        start = y
    region = left[max(0, start - 1) : end + 2]
    if region.size == 0:
        return 0
    columns = (region > 0).sum(axis=0).astype(np.float32)
    if columns.max() < 2:
        return 0
    kernel = np.array([1, 2, 1], np.float32) / 4
    smooth = np.convolve(columns, kernel, mode="same")
    threshold = max(2.0, float(smooth.max()) * 0.45)
    count = 0
    for index in range(1, len(smooth) - 1):
        if smooth[index] >= threshold and smooth[index] >= smooth[index - 1] and smooth[index] > smooth[index + 1]:
            count += 1
    return int(min(6, count))


def _read_enhance(card: np.ndarray) -> int | None:
    height, width = card.shape[:2]
    region = card[int(height * 0.40) : int(height * 0.80), int(width * 0.18) : int(width * 0.46)]
    if region.size == 0:
        return None
    hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array((35, 40, 60)), np.array((95, 255, 255)))
    if int(mask.sum() / 255) < 6:
        return 0
    ys, xs = np.where(mask > 0)
    crop = region[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    # The green paint is the glyph. Feed a white-on-dark image to the matcher.
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    green = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    painted = np.zeros_like(crop)
    painted[green > 0] = (255, 255, 255)
    # Where the mask missed the core of a stroke, keep the brighter green-channel pixels.
    painted[gray > 140] = (255, 255, 255)
    text, score = read_glyphs(painted)
    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits or score < 0.5:
        return None
    value = int(digits)
    return value if value <= 15 else None
