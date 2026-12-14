import cv2
import numpy as np
import winocr
from PIL import Image
from app.detect import find_cards

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
base_img = image
cards = find_cards(base_img)


def read_one(rect, scale=3):
    x, y, w, h = rect
    raw = base_img[y : y + h, x : min(base_img.shape[1] - 1, x + w + 10)]
    card = cv2.resize(raw, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    H, W = card.shape[:2]
    hsv = cv2.cvtColor(card, cv2.COLOR_BGR2HSV)
    panel = hsv[:, int(W * 0.45) :]
    purple = cv2.inRange(panel, np.array((118, 80, 90)), np.array((145, 255, 255)))
    row_counts = (purple > 0).sum(axis=1)
    # longest run of rows above 30% of the max
    thresh = max(8, int(row_counts.max() * 0.45))
    hot = row_counts >= thresh
    best = (0, 0)
    start = None
    for i, flag in enumerate(hot):
        if flag and start is None:
            start = i
        if not flag and start is not None:
            if i - start > best[1] - best[0]:
                best = (start, i)
            start = None
    if start is not None and H - start > best[1] - best[0]:
        best = (start, H)
    top, bot = best
    band_h = max(8, bot - top)
    print(f"purple {top}-{bot} band {band_h} H {H}")
    rows = [
        ("base", max(0, top - int(band_h * 1.15)), top),
        ("main", top, bot),
        ("sub1", bot, min(H, bot + int(band_h * 1.15))),
        ("sub2", min(H, bot + int(band_h * 1.15)), min(H, bot + int(band_h * 2.3))),
    ]

    def ocr(crop):
        if crop.size == 0 or crop.shape[0] < 4 or crop.shape[1] < 4:
            return ""
        big = cv2.resize(crop, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        pad = cv2.copyMakeBorder(big, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=(20, 20, 20))
        pil = Image.fromarray(cv2.cvtColor(pad, cv2.COLOR_BGR2RGB))
        return (winocr.recognize_pil_sync(pil, "en").get("text") or "").strip().replace("\n", " ")

    panel_x = int(W * 0.40)
    for name, y0, y1 in rows:
        band = card[y0:y1, panel_x:]
        bw = band.shape[1]
        if name == "main":
            cells = [("num", band[:, int(bw * 0.25) :])]
        else:
            mid = bw // 2
            cells = [
                ("L", band[:, int(bw * 0.18) : mid]),
                ("R", band[:, mid + int(bw * 0.18) :]),
            ]
        bits = [f"{label}:{ocr(cell)!r}" for label, cell in cells]
        print(f"  {name:5} {y0:3}-{y1:<3} {' '.join(bits)}")


read_one(cards[0]["rect"])
read_one(cards[1]["rect"])
