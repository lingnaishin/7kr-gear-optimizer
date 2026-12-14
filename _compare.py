import cv2
import numpy as np
from pathlib import Path

from app.sets import _badge

root = Path(r"D:\Projects\7kr-gear-optimizer")
names = ["vanguard", "avenger", "assassin", "paladin", "guardian"]
templates = []
for name in names:
    image = cv2.imread(str(root / "app" / "sets" / f"{name}.png"), cv2.IMREAD_GRAYSCALE)
    color = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    tile = cv2.resize(color, (80, 80), interpolation=cv2.INTER_NEAREST)
    cv2.putText(tile, name[:4], (2, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
    templates.append(tile)

ids = ["9b62d4e6", "054e5989", "6c118ff6", "b7389c2b", "acc27d6b"]
glyphs = []
for stem in ids:
    path = next((root / "data" / "thumbs").glob(stem + "*"))
    card = cv2.imread(str(path))
    glyph = _badge(card)
    color = cv2.cvtColor(glyph, cv2.COLOR_GRAY2BGR)
    tile = cv2.resize(color, (80, 80), interpolation=cv2.INTER_NEAREST)
    cv2.putText(tile, stem[:6], (2, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 255), 1)
    glyphs.append(tile)
sheet = np.vstack([np.hstack(templates), np.hstack(glyphs)])
cv2.imwrite(str(root / "data" / "card_crops" / "compare.png"), sheet)
print(sheet.shape)
