"""Read the game's small white numbers by matching glyph shapes.

Windows OCR drops these glyphs once they are only a few pixels tall. The font
is consistent, so each character is a tiny template learned from inventory
cards. Percent signs and digits are matched left to right.
"""

from __future__ import annotations

import uuid
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

_GLYPH_DIR = Path(__file__).resolve().parent / "glyphs"
LEARNED = Path(__file__).resolve().parent.parent / "data" / "learned_glyphs"
_HEIGHT = 16

# Filename stem prefix -> character. "pct" is the percent sign.
_CHAR_OF = {"pct": "%", "comma": ","}


_STEM = {"%": "pct", ",": "comma", ".": "dot"}


def forget_templates() -> None:
    _templates.cache_clear()


def learn_number(image: np.ndarray, text: str) -> int:
    """Save each glyph in a number crop as the character the user typed."""
    return _store_number(image, text, replace=False)


def relearn_number(image: np.ndarray, text: str) -> int:
    """Replace learned glyphs that read this number wrong, then save the correction."""
    return _store_number(image, text, replace=True)


def _store_number(image: np.ndarray, text: str, replace: bool) -> int:
    chars = list(text.strip().replace(" ", ""))
    if not chars or any(char not in "0123456789%," for char in chars) or not any(char.isdigit() for char in chars):
        raise ValueError("Type the number as digits, with % if it is a percent.")
    ink = _ink(image)
    if ink is None:
        raise ValueError("That crop has no number to learn.")
    glyphs = _glyphs(ink)
    if len(glyphs) != len(chars):
        raise ValueError(
            f"This crop has {len(glyphs)} shape{'s' if len(glyphs) != 1 else ''} "
            f"and you typed {len(chars)} character{'s' if len(chars) != 1 else ''}."
        )
    if replace:
        _drop_wrong_glyphs(glyphs, chars)
    LEARNED.mkdir(parents=True, exist_ok=True)
    for glyph, char in zip(glyphs, chars):
        canvas = (_fit(glyph).astype(np.uint8)) * 255
        cv2.imwrite(str(LEARNED / f"{_STEM.get(char, char)}_{uuid.uuid4().hex[:8]}.png"), canvas)
    forget_templates()
    return len(chars)


def _drop_wrong_glyphs(glyphs: list[np.ndarray], chars: list[str]) -> None:
    if not LEARNED.exists():
        return
    saved = []
    for path in LEARNED.glob("*.png"):
        stem = path.stem.split("_")[0]
        char = _CHAR_OF.get(stem, stem if len(stem) == 1 else "")
        image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if not char or image is None:
            continue
        saved.append((path, char, image > 127))
    for glyph, char in zip(glyphs, chars):
        fitted = _fit(glyph)
        for path, other, ink in saved:
            if other == char or not path.exists():
                continue
            ys, xs = np.where(ink)
            if len(ys) == 0:
                continue
            tight = _fit(ink[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1])
            width = fitted.shape[1]
            resized = cv2.resize(tight.astype(np.uint8), (width, _HEIGHT), interpolation=cv2.INTER_NEAREST) > 0
            if _iou(fitted, resized) >= 0.75:
                path.unlink()
    forget_templates()


def _ink(image: np.ndarray) -> np.ndarray | None:
    if image is None or image.size == 0:
        return None
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    peak = int(gray.max())
    if peak < 140:
        return None
    return gray >= max(160, peak - 50)


def read_number(image: np.ndarray) -> tuple[float | None, str, float]:
    """Return value, unit, and a 0-1 confidence for one number crop."""
    text, score = read_glyphs(image)
    return _value_of(text), "%" if "%" in text else "", score


def read_bright(image: np.ndarray) -> tuple[str, float]:
    """Read a number whose glyphs are the brightest pixels in the crop.

    Used after a card has been cut to its frame, where the frame itself is
    dimmer than the white digits.
    """
    if image is None or image.size == 0:
        return "", 0.0
    ink = _ink(image)
    if ink is None:
        return "", 0.0
    return _match_raw(ink)


def _match_raw(ink: np.ndarray) -> tuple[str, float]:
    templates = _templates()
    if not templates or int(ink.sum()) < 4:
        return "", 0.0
    chars: list[str] = []
    scores: list[float] = []
    for glyph in _glyphs(ink):
        fitted = _fit(glyph)
        aspect = fitted.shape[1] / _HEIGHT
        ranked: list[tuple[float, str]] = []
        for char, tmpl in templates:
            tmpl_aspect = tmpl.shape[1] / _HEIGHT
            if tmpl_aspect <= 0:
                continue
            ratio = aspect / tmpl_aspect
            if ratio < 0.55 or ratio > 1.75:
                continue
            resized = cv2.resize(tmpl.astype(np.uint8), (fitted.shape[1], _HEIGHT), interpolation=cv2.INTER_NEAREST) > 0
            ranked.append((_iou(fitted, resized), char))
        if not ranked:
            continue
        ranked.sort(reverse=True)
        raw, char = ranked[0]
        # Other copies of the same character are not a disagreement.
        rival = next((score for score, other in ranked if other != char), 0.0)
        if raw < 0.49 or raw - rival < 0.02:
            continue
        chars.append(char)
        scores.append(raw)
    if not chars:
        return "", 0.0
    return "".join(chars), float(sum(scores) / len(scores))


def read_glyphs(image: np.ndarray) -> tuple[str, float]:
    if image is None or image.size == 0:
        return "", 0.0
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    # Prefer the reading that accepts the most glyphs. A merged blob that
    # collapses "50" into one wrong digit loses to a threshold that separates them.
    best: tuple[str, float, int] = ("", 0.0, 0)
    for thresh in (145, 165, 185):
        ink = gray >= thresh
        if int(ink.sum()) < 4:
            continue
        text, score, count = _match_ink(ink)
        rank = (count, score)
        if rank > (best[2], best[1]) and count:
            best = (text, score, count)
    return best[0], best[1]


def _match_ink(ink: np.ndarray) -> tuple[str, float, int]:
    """Classify each separated glyph. A glyph is one character, not a slice of one."""
    templates = _templates()
    if not templates or ink.sum() < 4:
        return "", 0.0, 0
    chars: list[str] = []
    scores: list[float] = []
    for glyph in _glyphs(ink):
        fitted = _fit(glyph)
        best_char = ""
        best_score = 0.0
        aspect = fitted.shape[1] / _HEIGHT
        for char, tmpl in templates:
            tmpl_aspect = tmpl.shape[1] / _HEIGHT
            if tmpl_aspect <= 0:
                continue
            ratio = aspect / tmpl_aspect
            if ratio < 0.62 or ratio > 1.55:
                continue
            resized = cv2.resize(tmpl.astype(np.uint8), (fitted.shape[1], _HEIGHT), interpolation=cv2.INTER_NEAREST) > 0
            score = _iou(fitted, resized) * (1 - min(0.45, abs(1 - ratio)))
            if score > best_score:
                best_char, best_score = char, float(score)
        needed = 0.50 if best_char == "%" else 0.62
        if best_score < needed or not best_char:
            continue
        chars.append(best_char)
        scores.append(best_score)
    if not chars:
        return "", 0.0, 0
    return "".join(chars), float(sum(scores) / len(scores)), len(chars)


def _glyphs(ink: np.ndarray) -> list[np.ndarray]:
    cols = ink.sum(axis=0)
    spans: list[tuple[int, int]] = []
    start = None
    for index, count in enumerate(list(cols) + [0]):
        if count > 0 and start is None:
            start = index
        if count == 0 and start is not None:
            if index - start >= 2:
                spans.append((start, index))
            start = None
    glyphs = []
    for left, right in spans:
        piece = ink[:, left:right]
        rows = np.where(piece.any(axis=1))[0]
        if len(rows) == 0:
            continue
        glyphs.append(piece[rows.min() : rows.max() + 1])
    if not glyphs:
        return []
    typical = float(np.median([glyph.shape[0] for glyph in glyphs]))
    # Commas and dots sit under the line and are much shorter than a digit.
    return [glyph for glyph in glyphs if glyph.shape[0] >= typical * 0.55]


def _fit(glyph: np.ndarray) -> np.ndarray:
    ys = np.where(glyph.any(axis=1))[0]
    xs = np.where(glyph.any(axis=0))[0]
    if len(ys) == 0 or len(xs) == 0:
        return np.zeros((_HEIGHT, 1), dtype=bool)
    tight = glyph[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    width = max(1, int(round(tight.shape[1] * _HEIGHT / max(tight.shape[0], 1))))
    resized = cv2.resize(tight.astype(np.uint8), (width, _HEIGHT), interpolation=cv2.INTER_NEAREST)
    return resized > 0


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    if a.shape != b.shape:
        return 0.0
    inter = np.logical_and(a, b).sum()
    union = np.logical_or(a, b).sum()
    return float(inter) / float(union or 1)


def _value_of(text: str) -> float | None:
    cleaned = text.replace(",", "").replace(".", "")
    cleaned = cleaned.replace("%", "")
    if not cleaned.isdigit():
        return None
    return float(cleaned)


@lru_cache(maxsize=1)
def _templates() -> tuple[tuple[str, np.ndarray], ...]:
    found = []
    folders = [folder for folder in (_GLYPH_DIR, LEARNED) if folder.exists()]
    for folder in folders:
        found.extend(_load_glyphs(folder))
    return tuple(found)


def _load_glyphs(folder: Path) -> list[tuple[str, np.ndarray]]:
    found = []
    for path in sorted(folder.glob("*.png")):
        stem = path.stem.split("_")[0]
        char = _CHAR_OF.get(stem, stem if len(stem) == 1 else "")
        if not char:
            continue
        image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if image is None:
            continue
        ink = image > 127
        ys, xs = np.where(ink)
        if len(ys) == 0:
            continue
        tight = ink[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
        found.append((char, _fit(tight)))
    return found
