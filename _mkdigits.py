import cv2
import numpy as np
from pathlib import Path
from app.detect import find_cards

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = find_cards(image)[1]["image"]
panel = card[:, int(card.shape[1] * 0.40) :]
out = Path(r"D:\Projects\7kr-gear-optimizer\data\card_crops\glyphs")
out.mkdir(parents=True, exist_ok=True)

specs = [
    ("189", (30, 2, 13, 7), 165),
    ("16pct", (75, 15, 14, 6), 160),
    ("150", (30, 28, 13, 6), 180),
    ("8pct", (78, 28, 11, 6), 160),
    ("10pct", (28, 40, 15, 7), 180),
    ("tail", (78, 40, 11, 7), 160),
    ("1079", (70, 2, 19, 7), 175),
]

def runs(ink):
    cols = ink.sum(axis=0)
    spans = []
    start = None
    for i, c in enumerate(list(cols) + [0]):
        if c > 0 and start is None:
            start = i
        if c == 0 and start is not None:
            spans.append((start, i))
            start = None
    return spans

for name, (x, y, w, h), thresh in specs:
    gray = cv2.cvtColor(panel[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY)
    ink = gray >= thresh
    for i, (a, b) in enumerate(runs(ink)):
        glyph = ink[:, a:b]
        ys = np.where(glyph.any(axis=1))[0]
        glyph = glyph[ys.min() : ys.max() + 1]
        canvas = np.full((glyph.shape[0] * 16, glyph.shape[1] * 16), 255, np.uint8)
        big = cv2.resize(glyph.astype(np.uint8) * 255, (glyph.shape[1] * 16, glyph.shape[0] * 16), interpolation=cv2.INTER_NEAREST)
        canvas[:, :] = 255 - big
        path = out / f"{name}_{i}.png"
        cv2.imwrite(str(path), canvas)
        print(name, i, "shape", glyph.shape, path.name)
