import cv2
import numpy as np
from app.detect import find_cards
from app.digits import _fit, _iou, _templates

weapons = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg")
card = find_cards(weapons)[0]["image"]
panel = card[:, int(card.shape[1] * 0.38) :]
crop = panel[15:21, 78:82]
gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
print("gray\n", gray)
ink = gray >= 155
fitted = _fit(ink)
print("aspect", fitted.shape)
scores = []
for char, tmpl in _templates():
    ratio = (fitted.shape[1] / 16) / (tmpl.shape[1] / 16)
    if ratio < 0.62 or ratio > 1.55:
        continue
    resized = cv2.resize(tmpl.astype(np.uint8), (fitted.shape[1], 16), interpolation=cv2.INTER_NEAREST) > 0
    score = _iou(fitted, resized)
    scores.append((score, char, tmpl.shape, round(ratio, 2)))
scores.sort(reverse=True)
print(scores[:8])
