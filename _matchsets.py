"""Extract set templates and score them against saved gear cards."""
from pathlib import Path

import cv2
import numpy as np

src = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-3d39c5bd-eb24-47c1-983f-ad9724a34339.png")

# Hand-measured from the filter screenshot. Guardian was split by the contour pass.
BOXES = {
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
out = Path(r"D:\Projects\7kr-gear-optimizer\app\sets")
out.mkdir(parents=True, exist_ok=True)


def magenta(image):
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    # The filter icons are pink/magenta on a dark tile.
    return cv2.inRange(hsv, np.array((130, 30, 70)), np.array((179, 255, 255)))


templates = {}
for name, (x, y, w, h) in BOXES.items():
    crop = src[y : y + h, x : x + w]
    mask = magenta(crop)
    ys, xs = np.where(mask > 0)
    if len(ys) == 0:
        print("empty", name)
        continue
    tight = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    cv2.imwrite(str(out / f"{name}.png"), tight)
    templates[name] = cv2.resize(tight, (24, 24), interpolation=cv2.INTER_AREA)
    print(name, int(tight.sum() / 255), tight.shape)

thumbs = sorted(Path(r"D:\Projects\7kr-gear-optimizer\data\thumbs").glob("*.png"))
print("thumbs", len(thumbs))


def badge(card):
    h, w = card.shape[:2]
    region = card[: int(h * 0.78), : int(w * 0.42)]
    mask = magenta(region)
    # Prefer the lower-left badge over any stray pink in the artwork.
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best = None
    for c in cnts:
        x, y, bw, bh = cv2.boundingRect(c)
        area = cv2.contourArea(c)
        if area < 8 or bw > w * 0.25 or bh > h * 0.4:
            continue
        # Lower and lefter badges score higher.
        score = area + (h - y) * 0.2 - x * 0.05
        if best is None or score > best[0]:
            best = (score, x, y, bw, bh)
    if best is None:
        return None
    _, x, y, bw, bh = best
    pad = 1
    return mask[max(0, y - pad) : y + bh + pad, max(0, x - pad) : x + bw + pad]


def score(glyph, tmpl):
    g = cv2.resize(glyph, (24, 24), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    t = tmpl.astype(np.float32) / 255
    g = g - g.mean()
    t = t - t.mean()
    denom = np.linalg.norm(g) * np.linalg.norm(t)
    if denom == 0:
        return -1
    return float(np.dot(g.ravel(), t.ravel()) / denom)


hits = {name: 0 for name in templates}
unknown = 0
for path in thumbs:
    card = cv2.imread(str(path))
    glyph = badge(card)
    if glyph is None:
        unknown += 1
        print(path.name[:8], "no badge")
        continue
    ranked = sorted(((score(glyph, tmpl), name) for name, tmpl in templates.items()), reverse=True)
    top, second = ranked[0], ranked[1]
    hits[top[1]] += 1
    print(f"{path.name[:8]} {top[1]:16} {top[0]:.2f}  next {second[1]} {second[0]:.2f}")
print("counts", hits, "unknown", unknown)
