import cv2
import numpy as np
import winocr
from PIL import Image
from app.detect import find_cards

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
x, y, w, h = find_cards(image)[0]["rect"]
raw = image[y : y + h, x : x + w + 10]
# nearest upscale keeps hard pixels
card = cv2.resize(raw, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
H, W = card.shape[:2]
hsv = cv2.cvtColor(card, cv2.COLOR_BGR2HSV)
right = hsv[:, int(W * 0.48) :]
purple = cv2.inRange(right, np.array((118, 60, 80)), np.array((150, 255, 255)))
counts = (purple > 0).sum(axis=1)
top_rows = np.argsort(counts)[-8:]
print("max purple rows", sorted(int(i) for i in top_rows), "max", int(counts.max()), "H", H)
# use the row band around the peak
peak = int(np.argmax(counts))
print("peak", peak, "count", int(counts[peak]))
# expand while count stays high
lo = hi = peak
need = counts[peak] * 0.5
while lo > 0 and counts[lo - 1] > need:
    lo -= 1
while hi < H - 1 and counts[hi + 1] > need:
    hi += 1
print("bar", lo, hi)
bh = hi - lo + 1
rows = {
    "base": (max(0, lo - bh - 4), lo - 2),
    "main": (lo - 2, hi + 3),
    "sub1": (hi + 4, hi + 4 + bh + 6),
    "sub2": (hi + 4 + bh + 6, hi + 4 + 2 * (bh + 8)),
}


def lift(crop, tag):
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    thresh = max(150, int(np.percentile(gray, 90)))
    text = gray >= thresh
    print(f"    {tag} shape {crop.shape} thresh {thresh} pixels {int(text.sum())} max {int(gray.max())}")
    if text.sum() < 12:
        return ""
    ys, xs = np.where(text)
    # split left/right clusters if a wide gap exists
    order = np.argsort(xs)
    gaps = []
    xs_sorted = xs[order]
    for a, b in zip(xs_sorted, xs_sorted[1:]):
        if b - a > 10:
            gaps.append((a, b))
    boxes = [(xs.min(), xs.max())]
    if gaps:
        # rebuild clusters
        cuts = [int(xs.min())] 
        for a, b in gaps:
            cuts.append((a + b) // 2)
        cuts.append(int(xs.max()))
        boxes = list(zip(cuts, cuts[1:]))
    texts = []
    for x0, x1 in boxes:
        if x1 - x0 < 4:
            continue
        sub = text[:, x0 : x1 + 1]
        if sub.sum() < 8:
            continue
        sy, sx = np.where(sub)
        g = sub[sy.min() : sy.max() + 1, sx.min() : sx.max() + 1]
        canvas = np.full((g.shape[0], g.shape[1], 3), 20, np.uint8)
        canvas[g] = (250, 250, 250)
        big = cv2.resize(canvas, None, fx=6, fy=6, interpolation=cv2.INTER_NEAREST)
        big = cv2.dilate(big, np.ones((3, 3), np.uint8))
        pad = cv2.copyMakeBorder(big, 30, 30, 30, 30, cv2.BORDER_CONSTANT, value=(20, 20, 20))
        pil = Image.fromarray(pad)
        texts.append((winocr.recognize_pil_sync(pil, "en").get("text") or "").strip().replace("\n", " "))
    return texts


px = int(W * 0.38)
for name, (y0, y1) in rows.items():
    y0 = max(0, min(H - 1, y0))
    y1 = max(y0 + 1, min(H, y1))
    print(name, y0, y1)
    print("   ", lift(card[y0:y1, px:], name))
