"""Match a stat-icon crop to a learned silhouette.

Crops of the same icon are a few pixels and never hash the same, so a label
is stored on the shape. A match has to be very close. Anything uncertain stays
unlabeled for the teach screen.
"""

from __future__ import annotations

import uuid
from pathlib import Path

import cv2
import numpy as np

from app.catalog import SPLIT_STATS, STATS

_DIR = Path(__file__).resolve().parent / "stats"
LEARNED = Path(__file__).resolve().parent.parent / "data" / "learned_icons"
# File stem is the label stored on the icon. Split families (atk, hp, def)
# become flat or percent from the number's unit.
_NAMES = {
    "physical_attack": "atk",
    "physical_attack_hi": "atk",
    "all_attack": "atk",
    "all_attack_pct": "atk",
    "all_attack_pct_b": "atk",
    "defense": "def",
    "effect_resistance": "effect_res",
}
_MIN_SCORE = 0.80
_MIN_GAP = 0.08
_TEMPLATES: list[tuple[str, np.ndarray, str]] | None = None


def _family(stat: str) -> str:
    for family, pair in SPLIT_STATS.items():
        if stat == family or stat in pair:
            return family
    return stat


def match_stat(image: np.ndarray) -> str:
    return match_icon(image)[1]


def match_icon(image: np.ndarray) -> tuple[str, str, float]:
    """Return template name, stat id, and score. Empty when the outline is uncertain."""
    glyph = _glyph(image)
    if glyph is None:
        return "", "", 0.0
    ranked: list[tuple[float, str, str]] = []
    for name, template, stat in _templates():
        ranked.append((float(np.dot(glyph, template)), name, stat))
    if not ranked:
        return "", "", 0.0
    ranked.sort(reverse=True)
    # A correction saved from this crop outranks a built-in that named it wrong.
    learned = [item for item in ranked if "__" in item[1]]
    if learned and learned[0][0] >= 0.90:
        score, name, stat = learned[0]
        rival = next((item[0] for item in ranked if _family(item[2]) != _family(stat)), 0.0)
        if score >= _MIN_SCORE and score - rival >= -0.04:
            return name, stat, score
    score, name, stat = ranked[0]
    rival = next((item[0] for item in ranked if _family(item[2]) != _family(stat)), 0.0)
    if score < _MIN_SCORE or score - rival < _MIN_GAP:
        return "", "", score
    return name, stat, score


def relearn_icon(image: np.ndarray, stat: str) -> str:
    """Drop learned outlines that named this icon wrong, then save the correction."""
    _name, previous, _score = match_icon(image)
    _drop_other_learned(image, stat)
    learn_icon(image, stat)
    return previous


def learn_icon(image: np.ndarray, stat: str) -> str:
    """Remember this icon outline as the given stat."""
    allowed = set(STATS) | set(SPLIT_STATS)
    if stat not in allowed:
        raise ValueError("Choose a stat from the list.")
    mask = _mask(image)
    if mask is None:
        raise ValueError("That crop has no icon outline to learn.")
    LEARNED.mkdir(parents=True, exist_ok=True)
    folder = LEARNED / stat
    folder.mkdir(parents=True, exist_ok=True)
    name = uuid.uuid4().hex[:8]
    cv2.imwrite(str(folder / f"{name}.png"), mask)
    forget_templates()
    return name


def _drop_other_learned(image: np.ndarray, keep: str) -> None:
    glyph = _glyph(image)
    if glyph is None or not LEARNED.exists():
        return
    for stat_dir in LEARNED.iterdir():
        if not stat_dir.is_dir() or stat_dir.name == keep:
            continue
        for path in stat_dir.glob("*.png"):
            other = _glyph(cv2.imread(str(path), cv2.IMREAD_GRAYSCALE))
            if other is not None and float(np.dot(glyph, other)) >= _MIN_SCORE:
                path.unlink()
    forget_templates()


def forget_templates() -> None:
    global _TEMPLATES
    _TEMPLATES = None


def _templates() -> list[tuple[str, np.ndarray, str]]:
    global _TEMPLATES
    if _TEMPLATES is None:
        loaded: list[tuple[str, np.ndarray, str]] = []
        for name, stat in _NAMES.items():
            path = _DIR / f"{name}.png"
            glyph = _glyph(cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)) if path.exists() else None
            if glyph is not None:
                loaded.append((name, glyph, stat))
        if LEARNED.exists():
            for stat_dir in sorted(path for path in LEARNED.iterdir() if path.is_dir()):
                stat = stat_dir.name
                if stat not in set(STATS) | set(SPLIT_STATS):
                    continue
                for path in sorted(stat_dir.glob("*.png")):
                    glyph = _glyph(cv2.imread(str(path), cv2.IMREAD_GRAYSCALE))
                    if glyph is not None:
                        loaded.append((f"{stat}__{path.stem}", glyph, stat))
        _TEMPLATES = loaded
    return _TEMPLATES


def _mask(image: np.ndarray) -> np.ndarray | None:
    if image is None or image.size == 0:
        return None
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    mask = np.where(gray > 185, 255, 0).astype(np.uint8)
    ys, xs = np.where(mask)
    if len(ys) < 8:
        return None
    return mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]


def _glyph(image: np.ndarray) -> np.ndarray | None:
    if image is None or image.size == 0:
        return None
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    # Icons are near-white. A lower cut lets the purple main-stat bar into the shape.
    mask = (gray > 185).astype(np.float32)
    ys, xs = np.where(mask > 0)
    if len(ys) < 4:
        return None
    tight = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    return _unit(cv2.resize(tight, (16, 16), interpolation=cv2.INTER_AREA))


def _unit(glyph: np.ndarray) -> np.ndarray:
    centered = glyph.astype(np.float32) - float(glyph.mean())
    norm = float(np.linalg.norm(centered))
    if norm == 0:
        return centered.ravel()
    return (centered / norm).ravel()
