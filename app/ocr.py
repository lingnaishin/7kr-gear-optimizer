"""Read white game text with the Windows OCR engine."""

from __future__ import annotations

import threading

import cv2
import numpy as np
from PIL import Image

_lock = threading.Lock()
_engine_error: str | None = None


def engine_error() -> str | None:
    return _engine_error


def read_text(image: np.ndarray) -> str:
    """OCR a small BGR crop. Returns an empty string when the engine is unavailable."""
    global _engine_error
    if image is None or image.size == 0 or min(image.shape[:2]) < 2:
        return ""
    height = image.shape[0]
    scale = 4 if height < 28 else 3 if height < 48 else 2
    big = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    pad = cv2.copyMakeBorder(big, 18, 18, 18, 18, cv2.BORDER_CONSTANT, value=(32, 32, 32))
    pil = Image.fromarray(cv2.cvtColor(pad, cv2.COLOR_BGR2RGB))
    try:
        import winocr

        with _lock:
            result = winocr.recognize_pil_sync(pil, "en")
        _engine_error = None
        return (result.get("text") or "").strip()
    except Exception as exc:  # language pack missing or runtime failure
        _engine_error = str(exc)
        return ""
