import cv2
import numpy as np
from pathlib import Path

TEMPLATES = {}
for path in Path(r"D:\Projects\7kr-gear-optimizer\app\sets").glob("*.png"):
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    TEMPLATES[path.stem] = cv2.resize(image, (32, 32), interpolation=cv2.INTER_AREA)


def mask_of(image):
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, np.array((145, 60, 90)), np.array((175, 255, 255)))


def badge(card):
    h, w = card.shape[:2]
    region = card[int(h * 0.40) : int(h * 0.78), : int(w * 0.28)]
    mask = mask_of(region)
    ys, xs = np.where(mask > 0)
    if len(xs) < 8:
        return None
    return mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]


def score(glyph, tmpl):
    g = cv2.resize(glyph, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    t = tmpl.astype(np.float32)
    g = (g - g.mean()) / (g.std() + 1e-6)
    t = (t - t.mean()) / (t.std() + 1e-6)
    return float(np.mean(g * t))


hits = {}
for path in sorted(Path(r"D:\Projects\7kr-gear-optimizer\data\thumbs").glob("*.png")):
    card = cv2.imread(str(path))
    glyph = badge(card)
    if glyph is None:
        print(path.name[:8], "none")
        continue
    ranked = sorted(((score(glyph, tmpl), name) for name, tmpl in TEMPLATES.items()), reverse=True)
    a, b = ranked[0], ranked[1]
    hits[a[1]] = hits.get(a[1], 0) + 1
    gap = a[0] - b[0]
    print(f"{path.name[:8]} {a[1]:16} {a[0]:.2f} gap {gap:.2f} next {b[1]}")
print(hits)
