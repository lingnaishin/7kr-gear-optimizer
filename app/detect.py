"""Find gear cards in a Seven Knights Re:BIRTH inventory screenshot.

The inventory is a grid. Each card has a purple main-stat bar, which is stable
enough to locate every fully visible piece. Card size follows the grid pitch,
so it still works when the game window is resized.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from app.outline import outline_boxes

_FRAME = Path(__file__).resolve().parent.parent / "data" / "inventory_frame.json"
_FRAME_LIMIT = 0.35

# OpenCV hue for the highlighted main-stat row on the sample inventory.
_PURPLE_LO = np.array((118, 80, 90), dtype=np.uint8)
_PURPLE_HI = np.array((145, 255, 255), dtype=np.uint8)
# One inventory page is four columns by four rows. Anything past that is the
# clipped card at the bottom left, which is not a full piece.
_PAGE_LIMIT = 16


def find_cards(image: np.ndarray) -> list[dict]:
    """Return fully visible gear cards as BGR crops plus their grid slot.

    image: BGR uint8, the game window (or a full screenshot that contains it).
    Every card uses one width and one height, and cards in a column share x.
    """
    if image is None or image.size == 0:
        return []
    bars = _main_stat_bars(image)
    if len(bars) < 2:
        return _limit_page(_cards_from_boxes(image, outline_boxes(image)))
    pitch_x, pitch_y = _pitches(bars)
    if pitch_x < 20 or pitch_y < 16:
        return []

    height, width = image.shape[:2]
    cards = []
    for rect in _uniform_rects(image, bars, pitch_x, pitch_y):
        x, y, w, h = rect
        if x < 0 or y < 0 or x + w > width or y + h > height:
            continue
        if w < 24 or h < 16:
            continue
        crop = image[y : y + h, x : x + w]
        if crop.size == 0 or not _looks_like_card(crop):
            continue
        cards.append(
            {
                "rect": rect,
                "image": crop,
                "pitch": (pitch_x, pitch_y),
            }
        )
    cards = _snap_to_outline(image, cards, outline_boxes(image))
    cards = _without_partial_cards(cards)
    return _limit_page(cards)


def _limit_page(cards: list[dict]) -> list[dict]:
    """Keep the first 16 cards in reading order. The next one is the bad bottom-left crop."""
    cards.sort(key=lambda card: (card["rect"][1], card["rect"][0]))
    return cards[:_PAGE_LIMIT]


def _cards_from_boxes(image: np.ndarray, boxes: list[tuple[int, int, int, int]]) -> list[dict]:
    height, width = image.shape[:2]
    cards = []
    for x, y, box_w, box_h in boxes:
        if x < 0 or y < 0 or x + box_w > width or y + box_h > height:
            continue
        crop = image[y : y + box_h, x : x + box_w]
        if crop.size == 0 or not _looks_like_card(crop):
            continue
        cards.append({"rect": (x, y, box_w, box_h), "image": crop, "pitch": (box_w, box_h)})
    return cards


def _snap_to_outline(image: np.ndarray, cards: list[dict], boxes: list[tuple[int, int, int, int]]) -> list[dict]:
    """Replace a grid estimate with the outline box of that same card."""
    if not cards or not boxes:
        return cards
    height, width = image.shape[:2]
    used: set[int] = set()
    snapped = []
    for card in cards:
        rect = card["rect"]
        best_index = None
        best_score = 0.0
        for index, box in enumerate(boxes):
            if index in used:
                continue
            score = _iou(rect, box)
            if score > best_score:
                best_score = score
                best_index = index
        if best_index is None or best_score < 0.45:
            snapped.append(card)
            continue
        box = boxes[best_index]
        if box[2] * box[3] > rect[2] * rect[3] * 1.35:
            snapped.append(card)
            continue
        x, y, box_w, box_h = box
        if x < 0 or y < 0 or x + box_w > width or y + box_h > height:
            snapped.append(card)
            continue
        used.add(best_index)
        crop = image[y : y + box_h, x : x + box_w]
        snapped.append({**card, "rect": box, "image": crop})
    return snapped


def _iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x0 = max(ax, bx)
    y0 = max(ay, by)
    x1 = min(ax + aw, bx + bw)
    y1 = min(ay + ah, by + bh)
    inter = max(0, x1 - x0) * max(0, y1 - y0)
    union = aw * ah + bw * bh - inter
    return inter / union if union else 0.0


def _main_stat_bars(image: np.ndarray) -> list[tuple[int, int, int, int]]:
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, _PURPLE_LO, _PURPLE_HI)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    bars = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if h < 3 or w < 18 or h > w * 0.6:
            continue
        if w / max(h, 1) < 2.4:
            continue
        bars.append((x, y, w, h))
    if not bars:
        return []
    widths = sorted(bar[2] for bar in bars)
    median_w = widths[len(widths) // 2]
    return [bar for bar in bars if median_w * 0.55 <= bar[2] <= median_w * 1.55]


def _pitches(bars: list[tuple[int, int, int, int]]) -> tuple[int, int]:
    rows = _cluster_rows(bars)
    dx: list[int] = []
    for row in rows:
        xs = sorted(bar[0] for bar in row)
        dx.extend(b - a for a, b in zip(xs, xs[1:]) if 20 < (b - a) < 800)
    dy: list[int] = []
    centers = [int(np.mean([bar[1] for bar in row])) for row in rows]
    dy.extend(b - a for a, b in zip(centers, centers[1:]) if 12 < (b - a) < 400)
    pitch_x = int(np.median(dx)) if dx else 0
    pitch_y = int(np.median(dy)) if dy else 0
    return pitch_x, pitch_y


def _cluster_rows(bars: list[tuple[int, int, int, int]]) -> list[list[tuple[int, int, int, int]]]:
    ordered = sorted(bars, key=lambda bar: bar[1])
    rows: list[list[tuple[int, int, int, int]]] = []
    for bar in ordered:
        if not rows or bar[1] - rows[-1][0][1] > max(10, bar[3] * 1.4):
            rows.append([bar])
        else:
            rows[-1].append(bar)
    return rows


def _uniform_rects(
    image: np.ndarray,
    bars: list[tuple[int, int, int, int]],
    pitch_x: int,
    pitch_y: int,
) -> list[tuple[int, int, int, int]]:
    """One size for every card, snapped to the column and row of its stat bar."""
    top_pad, right_pad, bottom_from_bar = _frame_offsets(image, bars, pitch_x, pitch_y)
    card_w = int(pitch_x)
    card_h = int(pitch_y)
    # The portrait rises into the gap above the stat panel. That slack is what
    # separates one row's bottom border from the next row's stat border.
    extra = max(0, card_h - (top_pad + bottom_from_bar))
    raw = []
    for bx, by, bw, _bh in bars:
        raw.append((bx + bw + right_pad - card_w, by - top_pad - extra))
    columns = _cluster_values([x for x, _y in raw], pitch_x * 0.35)
    rows = _cluster_values([y for _x, y in raw], pitch_y * 0.35)
    col_x = [int(round(float(np.median(group)))) for group in columns]
    row_y = [int(round(float(np.median(group)))) for group in rows]
    rects = []
    seen: set[tuple[int, int]] = set()
    for bx, by, bw, bh in bars:
        cx = bx + bw / 2
        cy = by + bh / 2
        col = min(range(len(col_x)), key=lambda index: abs(col_x[index] + card_w / 2 - cx))
        row = min(range(len(row_y)), key=lambda index: abs(row_y[index] + card_h / 2 - cy))
        x, y = col_x[col], row_y[row]
        if not (x <= cx <= x + card_w and y <= cy <= y + card_h):
            continue
        if (col, row) in seen:
            continue
        seen.add((col, row))
        rects.append((x, y, card_w, card_h))
    return _shift_rects(rects, card_w, card_h)


def inventory_frame() -> dict:
    """Saved nudge for every inventory card box, as a fraction of the card."""
    if not _FRAME.is_file():
        return {"x": 0.0, "y": 0.0}
    try:
        data = json.loads(_FRAME.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"x": 0.0, "y": 0.0}
    if not isinstance(data, dict):
        return {"x": 0.0, "y": 0.0}
    return {"x": float(data.get("x") or 0), "y": float(data.get("y") or 0)}


def nudge_inventory(axis: str, delta: float) -> dict:
    if axis not in ("x", "y"):
        raise ValueError("Move the card left, right, up, or down.")
    if not -0.05 <= delta <= 0.05:
        raise ValueError("That step is too large.")
    frame = inventory_frame()
    frame[axis] = max(-_FRAME_LIMIT, min(_FRAME_LIMIT, frame[axis] + delta))
    if abs(frame["x"]) < 1e-6 and abs(frame["y"]) < 1e-6:
        _FRAME.unlink(missing_ok=True)
        return {"x": 0.0, "y": 0.0}
    _FRAME.parent.mkdir(parents=True, exist_ok=True)
    saved = {"x": round(frame["x"], 4), "y": round(frame["y"], 4)}
    _FRAME.write_text(json.dumps(saved, indent=2), encoding="utf-8")
    return saved


def set_inventory(x_percent: float | None, y_percent: float | None) -> dict:
    """Set the whole-card shift from percentages of the card. 1 means 1%."""
    frame = inventory_frame()
    if x_percent is not None:
        frame["x"] = _percent(x_percent)
    if y_percent is not None:
        frame["y"] = _percent(y_percent)
    if abs(frame["x"]) < 1e-6 and abs(frame["y"]) < 1e-6:
        _FRAME.unlink(missing_ok=True)
        return {"x": 0.0, "y": 0.0}
    _FRAME.parent.mkdir(parents=True, exist_ok=True)
    saved = {"x": round(frame["x"], 4), "y": round(frame["y"], 4)}
    _FRAME.write_text(json.dumps(saved, indent=2), encoding="utf-8")
    return saved


def _percent(value: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Type a percentage for the card box.") from exc
    fraction = number / 100
    limit = _FRAME_LIMIT * 100
    if not -limit <= number <= limit:
        raise ValueError(f"Keep the card box between -{limit:g}% and {limit:g}%.")
    return fraction


def reset_inventory_frame() -> dict:
    _FRAME.unlink(missing_ok=True)
    return {"x": 0.0, "y": 0.0}


def _shift_rects(rects: list[tuple[int, int, int, int]], card_w: int, card_h: int) -> list[tuple[int, int, int, int]]:
    frame = inventory_frame()
    dx = int(round(frame["x"] * card_w))
    dy = int(round(frame["y"] * card_h))
    if dx == 0 and dy == 0:
        return rects
    return [(x + dx, y + dy, width, height) for x, y, width, height in rects]


def _frame_offsets(
    image: np.ndarray,
    bars: list[tuple[int, int, int, int]],
    pitch_x: int,
    pitch_y: int,
) -> tuple[int, int, int]:
    """Median distance from the purple bar to the card's top, right, and bottom edges."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    bright = (hsv[:, :, 2] > 150) & (hsv[:, :, 1] < 120) & (hsv[:, :, 0] < 45)
    height, width = bright.shape
    tops: list[int] = []
    rights: list[int] = []
    bottoms: list[int] = []
    for bx, by, bw, bh in bars:
        y1 = max(0, by - int(pitch_y * 0.5))
        span = bright[y1:by, bx : min(width, bx + bw)]
        if span.size:
            rows = np.where(span.sum(axis=1) >= max(4, bw * 0.35))[0]
            if len(rows):
                tops.append(by - (y1 + int(rows[-1])))
        x0 = bx + bw - 2
        x1 = min(width, bx + bw + int(pitch_x * 0.12))
        span = bright[by : by + bh, x0:x1]
        if span.size:
            cols = np.where(span.sum(axis=0) >= max(2, bh * 0.4))[0]
            if len(cols):
                rights.append((x0 + int(cols[0])) - (bx + bw))
        y0 = by + bh
        y2 = min(height, by + int(pitch_y * 0.85))
        left = max(0, bx - int(pitch_x * 0.4))
        span = bright[y0:y2, left : min(width, bx + bw)]
        if span.size:
            rows = np.where(span.sum(axis=1) >= max(6, (min(width, bx + bw) - left) * 0.25))[0]
            if len(rows):
                bottoms.append((y0 + int(rows[0])) - by)
    top_pad = int(round(float(np.median(tops)))) if len(tops) >= max(2, len(bars) // 3) else int(round(pitch_y * 0.24))
    right_pad = int(round(float(np.median(rights)))) if len(rights) >= max(2, len(bars) // 3) else max(1, int(round(pitch_x * 0.01)))
    bottom = int(round(float(np.median(bottoms)))) if len(bottoms) >= max(2, len(bars) // 3) else int(round(pitch_y * 0.66))
    top_pad = min(max(top_pad, 1), int(pitch_y * 0.45))
    right_pad = min(max(right_pad, 0), int(pitch_x * 0.08))
    bottom = min(max(bottom, int(pitch_y * 0.4)), int(pitch_y * 0.9))
    return top_pad, right_pad, bottom


def _cluster_values(values: list[int], gap: float) -> list[list[int]]:
    ordered = sorted(values)
    groups: list[list[int]] = []
    for value in ordered:
        if not groups or value - groups[-1][-1] > gap:
            groups.append([value])
        else:
            groups[-1].append(value)
    return groups


def _looks_like_card(crop: np.ndarray) -> bool:
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    # Empty inventory slots are flat. A real card has an icon and white numbers.
    return float(gray.std()) > 18 and float(gray.mean()) > 28


def _without_partial_cards(cards: list[dict]) -> list[dict]:
    """Drop a row that is cut off by the bottom of the inventory.

    A full card's lower stat panel is busy with icons and numbers. A clipped
    card's box runs into the flat footer, so that area is much smoother.
    """
    if len(cards) < 2:
        return cards
    scores = [_lower_panel_std(card["image"]) for card in cards]
    typical = float(np.median(scores))
    if typical < 8:
        return cards
    return [card for card, score in zip(cards, scores) if score >= typical * 0.75]


def _lower_panel_std(crop: np.ndarray) -> float:
    height, width = crop.shape[:2]
    panel = crop[int(height * 0.55) : height - 2, int(width * 0.45) : width - 3]
    if panel.size == 0:
        return 0.0
    gray = cv2.cvtColor(panel, cv2.COLOR_BGR2GRAY)
    return float(gray.std())


_TABS = ("weapon", "armor", "accessory")


def inventory_tab(image: np.ndarray) -> str:
    """The highlighted Weapons, Armor, or Accessories tab, when that row is in the picture."""
    if image is None or image.size == 0:
        return ""
    selected = _selected_tab(image)
    if selected is None:
        return ""
    x, y, width, height = selected
    step = width + max(2, int(round(width * 0.04)))
    left = _dark_tabs(image, x, y, width, height, -step)
    if left >= len(_TABS):
        return ""
    return _TABS[left]


def _selected_tab(image: np.ndarray) -> tuple[int, int, int, int] | None:
    """The light beige pill. The other inventory tabs stay dark."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array((8, 18, 165), np.uint8), np.array((36, 120, 255), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 7), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best: tuple[int, tuple[int, int, int, int]] | None = None
    image_width = image.shape[1]
    for contour in contours:
        x, y, width, height = cv2.boundingRect(contour)
        if height < 12 or width < 70 or width > image_width * 0.55:
            continue
        if not 4 <= width / height <= 9:
            continue
        fill = float(mask[y : y + height, x : x + width].mean()) / 255
        if fill < 0.75:
            continue
        area = width * height
        if best is None or area > best[0]:
            best = (area, (x, y, width, height))
    return None if best is None else best[1]


def _dark_tabs(image: np.ndarray, x: int, y: int, width: int, height: int, step: int) -> int:
    count = 0
    for _ in range(6):
        x += step
        if not _dark_tab(image, x, y, width, height):
            break
        count += 1
    return count


def _dark_tab(image: np.ndarray, x: int, y: int, width: int, height: int) -> bool:
    image_height, image_width = image.shape[:2]
    if x < 0 or y < 0 or x + width > image_width or y + height > image_height:
        return False
    value = cv2.cvtColor(image[y : y + height, x : x + width], cv2.COLOR_BGR2HSV)[:, :, 2]
    return float(value.mean()) < 130 and int(value.max()) > 160
