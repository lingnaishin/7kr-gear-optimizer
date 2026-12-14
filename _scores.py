import cv2
from pathlib import Path

from app.sets import _badge, _score, _templates, identify_set

root = Path(r"D:\Projects\7kr-gear-optimizer\data\thumbs")
for path in sorted(root.glob("*.png")):
    card = cv2.imread(str(path))
    glyph = _badge(card)
    if glyph is None:
        print(path.name[:8], "none")
        continue
    ranked = sorted(((_score(glyph, tmpl), name) for name, tmpl in _templates().items()), reverse=True)
    a, b = ranked[0], ranked[1]
    kept = identify_set(card) or "-"
    print(f"{path.name[:8]} {a[1]:16} {a[0]:.2f} gap {a[0]-b[0]:.2f} -> {kept}")
