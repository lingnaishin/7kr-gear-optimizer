"""Name a gear set from the magenta badge on the item portrait.

The nine badges match the inventory set filter. A match is kept only when one
icon is clearly closer than the rest, so a blurry badge stays unlabeled.
"""

from __future__ import annotations

from pathlib import Path

import uuid

import cv2
import numpy as np

SET_DIR = Path(__file__).resolve().parent / "sets"
LEARNED = Path(__file__).resolve().parent.parent / "data" / "learned_sets"
_SIZE = 40
_MIN_SCORE = 0.48
_MIN_GAP = 0.18

_TEMPLATES: dict[str, np.ndarray] | None = None


def identify_badge(crop: np.ndarray) -> str:
    """Name the set from a crop that should contain only the magenta badge."""
    if crop is None or crop.size == 0:
        return ""
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array((140, 70, 80)), np.array((175, 255, 255)))
    ys, xs = np.where(mask > 0)
    if len(xs) < 8:
        return ""
    glyph = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    return _named(glyph, 0.45, 0.12)


def identify_set(card: np.ndarray) -> str:
    glyph = _badge(card)
    if glyph is None:
        return ""
    return _named(glyph, _MIN_SCORE, _MIN_GAP)


def learn_set(crop: np.ndarray, set_id: str) -> str:
    """Remember this magenta badge as the given set."""
    if not (SET_DIR / f"{set_id}.png").exists():
        raise ValueError("Choose a set from the list.")
    if crop is None or crop.size == 0:
        raise ValueError("That crop has no set badge to learn.")
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array((140, 70, 80)), np.array((175, 255, 255)))
    ys, xs = np.where(mask > 0)
    if len(xs) < 8:
        raise ValueError("That crop has no set badge to learn.")
    glyph = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    LEARNED.mkdir(parents=True, exist_ok=True)
    name = uuid.uuid4().hex[:8]
    cv2.imwrite(str(LEARNED / f"{set_id}__{name}.png"), glyph)
    forget_templates()
    return name


def relearn_set(crop: np.ndarray, set_id: str) -> str:
    """Drop a learned badge that named this set wrong, then save the correction."""
    previous = identify_badge(crop)
    _drop_other_learned(crop, set_id)
    learn_set(crop, set_id)
    return previous


def _drop_other_learned(crop: np.ndarray, keep: str) -> None:
    if crop is None or crop.size == 0 or not LEARNED.exists():
        return
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array((140, 70, 80)), np.array((175, 255, 255)))
    ys, xs = np.where(mask > 0)
    if len(xs) < 8:
        return
    glyph = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    for path in LEARNED.glob("*.png"):
        if _set_id(path.stem) == keep:
            continue
        image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if image is None:
            continue
        if _score(glyph, _square(image)) >= 0.75:
            path.unlink()
    forget_templates()


def forget_templates() -> None:
    global _TEMPLATES
    _TEMPLATES = None


def _set_id(name: str) -> str:
    return name.split("__", 1)[0]


def _named(glyph: np.ndarray, min_score: float, min_gap: float) -> str:
    """Name the set when it beats every other set, not a second copy of itself."""
    ranked = sorted(((_score(glyph, tmpl), name) for name, tmpl in _templates().items()), reverse=True)
    if not ranked:
        return ""
    best_score, best_name = ranked[0]
    best_id = _set_id(best_name)
    rival = next((score for score, name in ranked if _set_id(name) != best_id), -1.0)
    if best_score < min_score or best_score - rival < min_gap:
        return ""
    return best_id


def _templates() -> dict[str, np.ndarray]:
    global _TEMPLATES
    if _TEMPLATES is None:
        loaded = {}
        paths = list(sorted(SET_DIR.glob("*.png")))
        if LEARNED.exists():
            paths.extend(sorted(LEARNED.glob("*.png")))
        for path in paths:
            image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            if image is None:
                continue
            _, binary = cv2.threshold(image, 40, 255, cv2.THRESH_BINARY)
            loaded[path.stem] = _square(binary)
        _TEMPLATES = loaded
    return _TEMPLATES


def _badge(card: np.ndarray) -> np.ndarray | None:
    height, width = card.shape[:2]
    region = card[int(height * 0.38) : int(height * 0.82), : int(width * 0.32)]
    if region.size == 0:
        return None
    hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array((145, 70, 100)), np.array((175, 255, 255)))
    ys, xs = np.where(mask > 0)
    if len(xs) < 6:
        return None
    return mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]


def _square(mask: np.ndarray) -> np.ndarray:
    height, width = mask.shape[:2]
    side = max(height, width, 1)
    canvas = np.zeros((side, side), np.uint8)
    y = (side - height) // 2
    x = (side - width) // 2
    canvas[y : y + height, x : x + width] = mask
    return cv2.resize(canvas, (_SIZE, _SIZE), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def _score(glyph: np.ndarray, template: np.ndarray) -> float:
    sample = _square(glyph)
    sample = sample - sample.mean()
    reference = template - template.mean()
    denom = float(np.linalg.norm(sample) * np.linalg.norm(reference))
    if denom == 0:
        return -1.0
    return float(np.dot(sample.ravel(), reference.ravel()) / denom)
