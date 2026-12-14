import cv2
import numpy as np
import winocr
from PIL import Image
from app.detect import find_cards

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
cards = find_cards(image)


def lift(crop):
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    text = gray > 168
    if text.sum() < 8:
        return ""
    ys, xs = np.where(text)
    y0, y1 = max(0, ys.min() - 1), min(crop.shape[0], ys.max() + 2)
    x0, x1 = max(0, xs.min() - 1), min(crop.shape[1], xs.max() + 2)
    glyph = text[y0:y1, x0:x1]
    canvas = np.full((glyph.shape[0], glyph.shape[1], 3), 25, np.uint8)
    canvas[glyph] = (245, 245, 245)
    big = cv2.resize(canvas, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
    # thicken
    big = cv2.dilate(big, np.ones((2, 2), np.uint8))
    pad = cv2.copyMakeBorder(big, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=(25, 25, 25))
    pil = Image.fromarray(cv2.cvtColor(pad, cv2.COLOR_BGR2RGB))
    return (winocr.recognize_pil_sync(pil, "en").get("text") or "").strip().replace("\n", " ")


def bands(card):
    H, W = card.shape[:2]
    hsv = cv2.cvtColor(card, cv2.COLOR_BGR2HSV)
    panel = hsv[:, int(W * 0.45) :]
    purple = cv2.inRange(panel, np.array((118, 80, 90)), np.array((145, 255, 255)))
    counts = (purple > 0).sum(axis=1)
    thresh = max(8, int(counts.max() * 0.45)) if counts.max() else 1
    hot = np.where(counts >= thresh)[0]
    if len(hot) == 0:
        return []
    top, bot = int(hot.min()), int(hot.max()) + 1
    # the hot rows may include noise; take the densest contiguous run
    best_s, best_e, best = top, bot, 0
    s = hot[0]
    prev = hot[0]
    for y in list(hot) + [hot[-1] + 99]:
        if y > prev + 2:
            if prev - s > best:
                best_s, best_e, best = s, prev + 1, prev - s
            s = y
        prev = y
    top, bot = best_s, best_e
    bh = max(6, bot - top)
    return [
        ("base", max(0, top - int(bh * 1.2)), top),
        ("main", max(0, top - 1), min(H, bot + 1)),
        ("sub1", bot, min(H, bot + int(bh * 1.25))),
        ("sub2", min(H, bot + int(bh * 1.15)), min(H, bot + int(bh * 2.45))),
    ]


for index in (0, 1, 4):
    x, y, w, h = cards[index]["rect"]
    raw = image[y : y + h, x : min(image.shape[1] - 1, x + w + 8)]
    card = cv2.resize(raw, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    print("CARD", index)
    H, W = card.shape[:2]
    px = int(W * 0.40)
    for name, y0, y1 in bands(card):
        band = card[y0:y1, px:]
        bw = band.shape[1]
        if name == "main":
            parts = [("n", band)]
        else:
            mid = bw // 2
            parts = [("L", band[:, : mid]), ("R", band[:, mid:])]
        got = " ".join(f"{label}={lift(part)!r}" for label, part in parts)
        print(f"  {name} {got}")
