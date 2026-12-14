import cv2
import numpy as np
import winocr
from PIL import Image
from app.detect import find_cards

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
cards = find_cards(image)
x, y, w, h = cards[0]["rect"]
raw = image[max(0, y - 1) : y + h + 2, x : x + w + 14]
card = cv2.resize(raw, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
H, W = card.shape[:2]
hsv = cv2.cvtColor(card, cv2.COLOR_BGR2HSV)
mask = cv2.inRange(hsv, np.array((118, 70, 80)), np.array((150, 255, 255)))
ys = np.where(mask.any(axis=1))[0]
print("purple y", int(ys.min()), int(ys.max()), "H", H)
top, bot = int(ys.min()), int(ys.max())
band_h = bot - top
rows = {
    "base": (max(0, top - band_h - 2), top - 1),
    "main": (top - 1, bot + 2),
    "sub1": (bot + 2, bot + 2 + band_h + 2),
    "sub2": (bot + 2 + band_h + 2, min(H, bot + 2 + 2 * (band_h + 4))),
}
panel_x = int(W * 0.42)


def ocr(crop):
    big = cv2.resize(crop, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    pad = cv2.copyMakeBorder(big, 18, 18, 18, 18, cv2.BORDER_CONSTANT, value=(25, 25, 25))
    pil = Image.fromarray(cv2.cvtColor(pad, cv2.COLOR_BGR2RGB))
    return (winocr.recognize_pil_sync(pil, "en").get("text") or "").strip().replace("\n", " ")


for name, (y0, y1) in rows.items():
    print(name, y0, y1)
    band = card[y0:y1, panel_x:]
    bw = band.shape[1]
    if name == "main":
        cells = [("num", band[:, int(bw * 0.35) :])]
    else:
        mid = bw // 2
        cells = [("L", band[:, int(bw * 0.16) : mid - 2]), ("R", band[:, mid + int(bw * 0.16) :])]
    for label, cell in cells:
        if cell.size == 0:
            print("  empty", label)
            continue
        print(f"  {label} {ocr(cell)!r}")
