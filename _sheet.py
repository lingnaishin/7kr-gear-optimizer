import cv2
import numpy as np
from pathlib import Path

paths = sorted(Path(r"D:\Projects\7kr-gear-optimizer\data\thumbs").glob("*.png"))
cells = []
for path in paths:
    card = cv2.imread(str(path))
    h, w = card.shape[:2]
    badge = card[int(h * 0.36) : int(h * 0.82), : int(w * 0.34)]
    zoom = cv2.resize(badge, (160, 110), interpolation=cv2.INTER_NEAREST)
    cv2.putText(zoom, path.name[:6], (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    cells.append(zoom)
rows = []
for start in range(0, len(cells), 8):
    chunk = cells[start : start + 8]
    while len(chunk) < 8:
        chunk.append(np.zeros_like(cells[0]))
    rows.append(np.hstack(chunk))
sheet = np.vstack(rows)
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\badge_sheet.png", sheet)
print(sheet.shape, len(paths))
