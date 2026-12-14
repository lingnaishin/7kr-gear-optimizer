import cv2
import numpy as np
from pathlib import Path


def magenta(image):
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, np.array((140, 40, 80)), np.array((175, 255, 255)))


def hu(mask):
    moments = cv2.HuMoments(cv2.moments(mask)).flatten()
    return -np.sign(moments) * np.log10(np.abs(moments) + 1e-12)


templates = {}
src = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-3d39c5bd-eb24-47c1-983f-ad9724a34339.png")
boxes = {
    "vanguard": (388, 73, 34, 34),
    "bounty_tracker": (727, 73, 33, 34),
    "paladin": (51, 133, 33, 33),
    "gatekeeper": (387, 132, 35, 33),
    "guardian": (720, 128, 40, 40),
    "assassin": (50, 189, 34, 34),
    "avenger": (388, 191, 34, 32),
    "spellweaver": (727, 190, 33, 33),
    "orchestrator": (51, 248, 33, 33),
}
for name, (x, y, w, h) in boxes.items():
    mask = magenta(src[y : y + h, x : x + w])
    templates[name] = hu(mask)

hits = {}
for path in sorted(Path(r"D:\Projects\7kr-gear-optimizer\data\thumbs").glob("*.png")):
    card = cv2.imread(str(path))
    h, w = card.shape[:2]
    region = card[int(h * 0.42) : int(h * 0.78), : int(w * 0.30)]
    mask = magenta(region)
    if int(mask.sum() / 255) < 8:
        print(path.name[:8], "none")
        continue
    ys, xs = np.where(mask > 0)
    glyph = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    vec = hu(glyph)
    ranked = sorted(((float(np.linalg.norm(vec - tmpl)), name) for name, tmpl in templates.items()))
    a, b = ranked[0], ranked[1]
    hits[a[1]] = hits.get(a[1], 0) + 1
    print(f"{path.name[:8]} {a[1]:16} {a[0]:.2f} next {b[1]} {b[0]:.2f}")
print(hits)
