import cv2
import numpy as np
from pathlib import Path


def square(mask, size=40):
    h, w = mask.shape
    side = max(h, w, 1)
    canvas = np.zeros((side, side), np.uint8)
    y = (side - h) // 2
    x = (side - w) // 2
    canvas[y : y + h, x : x + w] = mask
    return cv2.resize(canvas, (size, size), interpolation=cv2.INTER_AREA)


TEMPLATES = {}
for path in Path(r"D:\Projects\7kr-gear-optimizer\app\sets").glob("*.png"):
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    _, binary = cv2.threshold(image, 40, 255, cv2.THRESH_BINARY)
    TEMPLATES[path.stem] = square(binary).astype(np.float32) / 255


def magenta(image):
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, np.array((145, 70, 100)), np.array((175, 255, 255)))


def badge(card):
    h, w = card.shape[:2]
    region = card[int(h * 0.38) : int(h * 0.82), : int(w * 0.32)]
    mask = magenta(region)
    ys, xs = np.where(mask > 0)
    if len(xs) < 6:
        return None
    return mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]


def score(glyph, tmpl):
    g = square(glyph).astype(np.float32) / 255
    g = g - g.mean()
    t = tmpl - tmpl.mean()
    return float(np.dot(g.ravel(), t.ravel()) / (np.linalg.norm(g) * np.linalg.norm(t) + 1e-6))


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
    print(f"{path.name[:8]} {a[1]:16} {a[0]:.2f} gap {a[0] - b[0]:.2f}")
print(hits)
