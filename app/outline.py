"""Cut a gear card out along its beige frame.

The inventory draws every piece inside the same rounded rectangle. Reading
positions from that frame keeps the icon and the number in the same place
when the screenshot has a dark margin around the card.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

# Measured from the card frame: hue 23, saturation 49, value 193.
_BEIGE_LO = np.array((10, 12, 150), np.uint8)
_BEIGE_HI = np.array((40, 110, 240), np.uint8)

# Every stat icon is the same square, placed on the frame.
# Center is (x fraction of width, y fraction of height). Side is a fraction of height.
# The x fraction is only a fallback. The live x comes from the dark stat panel,
# so a full-inventory crop and a single pasted card put the square on the symbol.
ICON_PX = 32
ICON_SIDE = 0.24
ICON_CENTERS: dict[str, tuple[float, float]] = {
    "base_icon": (0.442, 0.12),
    "base_r_icon": (0.748, 0.12),
    "main_icon": (0.442, 0.38),
    "l1_icon": (0.442, 0.633),
    "r1_icon": (0.748, 0.633),
    "l2_icon": (0.442, 0.884),
    "r2_icon": (0.748, 0.884),
}
_LEFT_ICONS = {"base_icon", "main_icon", "l1_icon", "l2_icon"}
# Armor shows defense and HP on the row above the main stat. Weapons do not.
ARMOR_SLOTS = {"base_r_icon", "base_l_num"}
# Right-column center minus left-column center, as a fraction of card width.
_RIGHT_GAP = 0.306

# Fractions of the card interior, after the frame stroke is removed.
# (x0, x1, y0, y1)
SLOTS: dict[str, tuple[float, float, float, float]] = {
    "base_num": (0.78, 0.97, 0.04, 0.28),
    "base_l_num": (0.52, 0.68, 0.04, 0.28),
    "main_num": (0.78, 0.97, 0.30, 0.52),
    "l1_num": (0.52, 0.68, 0.54, 0.74),
    "r1_num": (0.82, 0.97, 0.54, 0.74),
    "l2_num": (0.52, 0.68, 0.76, 0.96),
    "r2_num": (0.82, 0.97, 0.76, 0.96),
    "enhance": (0.18, 0.38, 0.52, 0.80),
    # Kept so the badge is still a named slot. The box itself is a square, from _badge_square.
    "badge": (0.00, 0.16, 0.48, 0.82),
    "stars": (0.02, 0.40, 0.78, 0.99),
}


def slot_names(slot: str = "") -> list[str]:
    """Reading boxes. The armor pair stays off a weapon card."""
    names = list(ICON_CENTERS) + list(SLOTS)
    if slot != "armor":
        names = [name for name in names if name not in ARMOR_SLOTS]
    return names


def outline_boxes(image: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Every equipment card, measured from its beige outline.

    The top and bottom strokes are the straight parts of the frame. The four
    corners pull the box out to the rounded ends, so neighboring cards stay
    outside the crop.
    """
    if image is None or image.size == 0:
        return []
    height, width = image.shape[:2]
    mask = cv2.inRange(cv2.cvtColor(image, cv2.COLOR_BGR2HSV), _BEIGE_LO, _BEIGE_HI)
    # A filled tab is beige too. The card outline is only a few pixels thick.
    thick = cv2.erode(mask, np.ones((5, 7), np.uint8))
    mask[thick > 0] = 0
    min_len = max(36, width // 28)
    strokes = [item for item in _horizontal_strokes(mask, min_len) if item[3] - item[1] <= 4]
    if not strokes:
        return []
    lengths = sorted(item[2] - item[0] for item in strokes)
    median = lengths[len(lengths) // 2]
    strokes = [item for item in strokes if median * 0.72 <= (item[2] - item[0]) <= median * 1.35]
    strokes.sort(key=lambda item: (item[0], item[1]))
    partners = [_card_bottom(strokes, index) for index in range(len(strokes))]
    used: set[int] = set()
    boxes = []
    for index, top in enumerate(strokes):
        if index in used:
            continue
        bottom_index = partners[index]
        # A broken bottom edge drops out, and the nearest stroke in range is
        # then the next card's top. That top still has its own bottom, so it
        # stays a top instead of being swallowed by the card above.
        if bottom_index is None or bottom_index in used or partners[bottom_index] is not None:
            continue
        used.add(index)
        used.add(bottom_index)
        bottom = strokes[bottom_index]
        x0 = min(top[0], bottom[0])
        x1 = max(top[2], bottom[2])
        y0 = top[1]
        y1 = bottom[3]
        radius = 4
        for cx, cy, sx, sy in ((x0, y0, -1, -1), (x1, y0, 1, -1), (x0, y1, -1, 1), (x1, y1, 1, 1)):
            xa = max(0, cx - radius if sx < 0 else cx)
            xb = min(width - 1, cx if sx < 0 else cx + radius)
            ya = max(0, cy - radius if sy < 0 else cy)
            yb = min(height - 1, cy if sy < 0 else cy + radius)
            ys, xs = np.where(mask[ya : yb + 1, xa : xb + 1] > 0)
            if len(xs) == 0:
                continue
            if sx < 0:
                x0 = min(x0, int(xs.min()) + xa)
            else:
                x1 = max(x1, int(xs.max()) + xa)
            if sy < 0:
                y0 = min(y0, int(ys.min()) + ya)
            else:
                y1 = max(y1, int(ys.max()) + ya)
        if x1 - x0 < 48 or y1 - y0 < 24:
            continue
        boxes.append((x0, y0, x1 - x0 + 1, y1 - y0 + 1))
    boxes.sort(key=lambda box: (box[1], box[0]))
    return boxes


def _card_bottom(strokes: list[list[int]], index: int) -> int | None:
    """Nearest stroke below this one that sits one card height away."""
    top = strokes[index]
    top_width = top[2] - top[0]
    best: tuple[int, int] | None = None
    for other, bottom in enumerate(strokes):
        if other == index:
            continue
        overlap = min(top[2], bottom[2]) - max(top[0], bottom[0])
        if overlap < top_width * 0.65:
            continue
        gap = bottom[1] - top[3]
        if gap <= 2:
            continue
        if best is None or gap < best[0]:
            best = (gap, other)
    if best is None or not 0.30 * top_width <= best[0] <= 0.50 * top_width:
        return None
    return best[1]


def _horizontal_strokes(mask: np.ndarray, min_len: int) -> list[list[int]]:
    """Long beige runs, joined across a small break and a one-pixel-tall stroke."""
    raw = []
    height = mask.shape[0]
    for y in range(height):
        xs = np.where(mask[y] > 0)[0]
        if len(xs) == 0:
            continue
        start = int(xs[0])
        prev = start
        for x in xs[1:]:
            x = int(x)
            if x > prev + 8:
                if prev - start + 1 >= min_len:
                    raw.append([start, y, prev, y])
                start = x
            prev = x
        if prev - start + 1 >= min_len:
            raw.append([start, y, prev, y])
    raw.sort(key=lambda item: (item[1], item[0]))
    merged = []
    for item in raw:
        if merged:
            last = merged[-1]
            if item[1] <= last[3] + 2 and abs(item[0] - last[0]) < 8 and abs(item[2] - last[2]) < 8:
                last[0] = min(last[0], item[0])
                last[2] = max(last[2], item[2])
                last[3] = item[1]
                continue
        merged.append(item)
    return merged


def trim_to_outline(image: np.ndarray) -> tuple[np.ndarray | None, tuple[int, int, int, int] | None]:
    """Return the card interior and the frame box when a margin surrounds the frame."""
    if image is None or image.size == 0:
        return None, None
    height, width = image.shape[:2]
    mask = cv2.inRange(cv2.cvtColor(image, cv2.COLOR_BGR2HSV), _BEIGE_LO, _BEIGE_HI)
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best: tuple[int, int, int, int] | None = None
    best_area = 0
    for contour in contours:
        x, y, box_w, box_h = cv2.boundingRect(contour)
        if box_h < 24 or box_w < 48:
            continue
        ratio = box_w / box_h
        if not 1.6 <= ratio <= 4.8:
            continue
        # A frame sitting in a dark margin. A crop that already is the card
        # touches the edges and is left to the grid reader.
        if x < 2 or y < 2 or x + box_w > width - 2 or y + box_h > height - 2:
            continue
        area = box_w * box_h
        if area > best_area:
            best_area = area
            best = (x, y, box_w, box_h)
    if best is None or best_area < 0.35 * width * height:
        return None, None
    interior = _inset(image, best)
    if interior is None:
        return None, None
    return interior, best


def slot_view(image: np.ndarray) -> np.ndarray:
    """The same interior a single pasted piece uses, also for one inventory crop."""
    interior, _box = trim_to_outline(image)
    if interior is not None:
        return interior
    if image is None or image.size == 0:
        return image
    height, width = image.shape[:2]
    if height < 24 or width < 48 or width > 700 or not 1.6 <= width / height <= 4.8:
        return image
    # A crop from a full inventory already is the card, so the frame touches the edges.
    wide_lo = np.array((8, 15, 110), np.uint8)
    wide_hi = np.array((40, 160, 255), np.uint8)
    frame = _frame_box(image, wide_lo, wide_hi, (5, 7), allow_touch=True)
    if frame is None or frame[3] < height * 0.75 or frame[2] < width * 0.7:
        return image
    interior = _inset(image, frame)
    return image if interior is None else interior


def _frame_box(
    image: np.ndarray,
    lo: np.ndarray,
    hi: np.ndarray,
    close: tuple[int, int],
    allow_touch: bool,
) -> tuple[int, int, int, int] | None:
    height, width = image.shape[:2]
    mask = cv2.inRange(cv2.cvtColor(image, cv2.COLOR_BGR2HSV), lo, hi)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones(close, np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best: tuple[int, int, int, int] | None = None
    best_area = 0
    for contour in contours:
        x, y, box_w, box_h = cv2.boundingRect(contour)
        if box_h < 16 or box_w < 36:
            continue
        ratio = box_w / box_h
        if not 1.6 <= ratio <= 4.8:
            continue
        touches = x < 2 or y < 2 or x + box_w > width - 2 or y + box_h > height - 2
        if touches and not allow_touch:
            continue
        area = box_w * box_h
        if area > best_area:
            best_area = area
            best = (x, y, box_w, box_h)
    return best


def _inset(image: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray | None:
    x, y, box_w, box_h = box
    inset = max(1, int(round(box_h * 0.035)))
    x0, y0 = x + inset, y + inset
    x1, y1 = x + box_w - inset, y + box_h - inset
    if x1 - x0 < 24 or y1 - y0 < 16:
        return None
    return image[y0:y1, x0:x1]


_OFFSETS = Path(__file__).resolve().parent.parent / "data" / "slot_offsets.json"
_SHIFT_LIMIT = 0.45


def box_layout(slot: str = "") -> list[dict]:
    """Each reading box and the nudge saved for it, as a fraction of the card."""
    saved = _load_offsets()
    layout = []
    for name in slot_names(slot):
        shift = saved.get(name) or {}
        layout.append({"name": name, "x": float(shift.get("x") or 0), "y": float(shift.get("y") or 0)})
    return layout


def nudge_slot(name: str, axis: str, delta: float) -> list[dict]:
    if name not in ICON_CENTERS and name not in SLOTS:
        raise ValueError("Unknown box.")
    if axis not in ("x", "y"):
        raise ValueError("Move the box left, right, up, or down.")
    if not -0.05 <= delta <= 0.05:
        raise ValueError("That step is too large.")
    saved = _load_offsets()
    shift = saved.get(name) or {"x": 0.0, "y": 0.0}
    shift[axis] = max(-_SHIFT_LIMIT, min(_SHIFT_LIMIT, float(shift.get(axis) or 0) + delta))
    if abs(shift["x"]) < 1e-6 and abs(shift["y"]) < 1e-6:
        saved.pop(name, None)
    else:
        saved[name] = {"x": round(shift["x"], 4), "y": round(shift["y"], 4)}
    _save_offsets(saved)
    return box_layout()


def reset_slot_offsets() -> list[dict]:
    _save_offsets({})
    return box_layout()


def _load_offsets() -> dict:
    if not _OFFSETS.is_file():
        return {}
    try:
        data = json.loads(_OFFSETS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_offsets(data: dict) -> None:
    _OFFSETS.parent.mkdir(parents=True, exist_ok=True)
    _OFFSETS.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _shift(name: str, width: int, height: int) -> tuple[int, int]:
    shift = _load_offsets().get(name) or {}
    return int(round(float(shift.get("x") or 0) * width)), int(round(float(shift.get("y") or 0) * height))


def slot_rect(card: np.ndarray, name: str) -> tuple[int, int, int, int]:
    """Pixel box of a slot. Stat icons and the set badge are exact squares."""
    height, width = card.shape[:2]
    if name == "badge":
        x, y, box_w, box_h = _badge_square(card)
    elif name in ICON_CENTERS:
        side = max(8, int(round(height * ICON_SIDE)))
        _cx, cy = ICON_CENTERS[name]
        center_x = _icon_center_x(card, name, side)
        x = int(round(center_x - side / 2))
        y = int(round(cy * height - side / 2))
        box_w = box_h = side
    else:
        x0, x1, y0, y1 = SLOTS[name]
        x = int(round(width * x0))
        y = int(round(height * y0))
        box_w = max(1, int(round(width * x1)) - x)
        box_h = max(1, int(round(height * y1)) - y)
    dx, dy = _shift(name, width, height)
    return x + dx, y + dy, box_w, box_h


def _icon_center_x(card: np.ndarray, name: str, side: int) -> int:
    """Left icons sit one square into the stat panel. Right icons keep the same gap."""
    width = card.shape[1]
    panel = _stat_panel_left(card)
    if panel is None:
        return int(round(ICON_CENTERS[name][0] * width))
    # The panel edge sits a little left of the symbol. Nudge the square right
    # so the glyph, including the side that was hanging out, stays inside.
    left = panel + side + int(round(card.shape[0] * 0.042))
    if name in _LEFT_ICONS:
        return left
    return left + int(round(_RIGHT_GAP * width))


def _stat_panel_left(card: np.ndarray) -> int | None:
    """X where the orange portrait gives way to the dark stat panel."""
    height, width = card.shape[:2]
    y0, y1 = int(height * 0.12), int(height * 0.42)
    band = card[y0:y1]
    if band.size == 0:
        return None
    hsv = cv2.cvtColor(band, cv2.COLOR_BGR2HSV)
    sat = hsv[:, :, 1].astype(np.float32).mean(axis=0)
    val = hsv[:, :, 2].astype(np.float32).mean(axis=0)
    start = int(width * 0.28)
    stop = int(width * 0.55)
    for x in range(start, stop):
        if sat[x : x + 10].mean() < 50 and val[x : x + 10].mean() < 100:
            return x
    return None


def _badge_square(card: np.ndarray) -> tuple[int, int, int, int]:
    """A square on the magenta set badge, the same side as a stat icon."""
    height, width = card.shape[:2]
    side = max(8, int(round(height * ICON_SIDE)))
    hsv = cv2.cvtColor(card, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array((140, 60, 40), np.uint8), np.array((175, 255, 255), np.uint8))
    mask[:, int(width * 0.30) :] = 0
    mask[: int(height * 0.40), :] = 0
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best: tuple[int, int, int, int] | None = None
    best_area = 0.0
    for contour in contours:
        x, y, box_w, box_h = cv2.boundingRect(contour)
        if box_h < side * 0.55 or box_w < side * 0.55:
            continue
        if box_w > side * 1.6 or box_h > side * 1.6:
            continue
        if not 0.75 <= box_w / max(box_h, 1) <= 1.35:
            continue
        area = float(cv2.contourArea(contour))
        if area > best_area:
            best_area = area
            best = (x, y, box_w, box_h)
    if best is None:
        top = int(round(0.68 * height - side / 2))
        return 0, top, side, side
    x, y, box_w, box_h = best
    span = max(box_w, box_h)
    cx = x + box_w / 2
    cy = y + box_h / 2
    return int(round(cx - span / 2)), int(round(cy - span / 2)), span, span


def slot_crop(card: np.ndarray, name: str) -> np.ndarray:
    x, y, box_w, box_h = slot_rect(card, name)
    crop = _window(card, x, y, box_w, box_h)
    if name in ICON_CENTERS:
        return cv2.resize(crop, (ICON_PX, ICON_PX), interpolation=cv2.INTER_AREA)
    return crop


def _window(image: np.ndarray, x: int, y: int, box_w: int, box_h: int) -> np.ndarray:
    """Crop a box, padding with black when it hangs off the frame so the content stays put."""
    height, width = image.shape[:2]
    canvas = np.zeros((box_h, box_w, image.shape[2]), np.uint8)
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(width, x + box_w), min(height, y + box_h)
    if x1 <= x0 or y1 <= y0:
        return canvas
    canvas[y0 - y : y0 - y + (y1 - y0), x0 - x : x0 - x + (x1 - x0)] = image[y0:y1, x0:x1]
    return canvas
