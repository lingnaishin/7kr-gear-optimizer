import cv2
import numpy as np
from pathlib import Path

TEMPLATES = {}
for path in sorted(Path(r"D:\Projects\7kr-gear-optimizer\app\sets").glob("*.png")):
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    _, binary = cv2.threshold(image, 40, 255, cv2.THRESH_BINARY)
    TEMPLATES[path.stem] = binary


def magenta(image):
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, np.array((145, 70, 100)), np.array((175, 255, 255)))


def identify(card):
    h, w = card.shape[:2]
    region = magenta(card[int(h * 0.35) : int(h * 0.85), : int(w * 0.34)])
    if int(region.sum() / 255) < 6:
        return None
    region = cv2.dilate(region, np.ones((2, 2), np.uint8), iterations=1)
    scores = []
    for name, tmpl in TEMPLATES.items():
        best = -1.0
        for scale in (0.28, 0.36, 0.44, 0.52, 0.64):
            tw = max(6, int(tmpl.shape[1] * scale))
            th = max(6, int(tmpl.shape[0] * scale))
            if tw >= region.shape[1] or th >= region.shape[0]:
                continue
            small = cv2.resize(tmpl, (tw, th), interpolation=cv2.INTER_AREA)
            result = cv2.matchTemplate(region, small, cv2.TM_CCOEFF_NORMED)
            best = max(best, float(result.max()))
        scores.append((best, name))
    scores.sort(reverse=True)
    return scores[0], scores[1]


hits = {}
for path in sorted(Path(r"D:\Projects\7kr-gear-optimizer\data\thumbs").glob("*.png")):
    card = cv2.imread(str(path))
    found = identify(card)
    if found is None:
        print(path.name[:8], "none")
        continue
    a, b = found
    hits[a[1]] = hits.get(a[1], 0) + 1
    print(f"{path.name[:8]} {a[1]:16} {a[0]:.2f} gap {a[0] - b[0]:.2f}")
print(hits)
