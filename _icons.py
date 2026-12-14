import cv2
import numpy as np
from pathlib import Path

ids = [
    "054e5989", "13bcc016", "17d49fc5", "29592537", "5cb32e74", "60d0cdeb",
    "6c118ff6", "b67503ef", "b7389c2b", "bcbb3024", "d56b32f3", "e541553d",
    "94b15a59", "9b62d4e6", "acc27d6b", "fc189ba1",
]
root = Path(r"D:\Projects\7kr-gear-optimizer\data\thumbs")
cells = []
for stem in ids:
    matches = list(root.glob(stem + "*"))
    card = cv2.imread(str(matches[0]))
    h, w = card.shape[:2]
    hsv = cv2.cvtColor(card, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array((145, 70, 90)), np.array((175, 255, 255)))
    # Badge sits on the left of the portrait, above the stars.
    mask[:, int(w * 0.30) :] = 0
    mask[: int(h * 0.30), :] = 0
    mask[int(h * 0.82) :, :] = 0
    ys, xs = np.where(mask > 0)
    if len(xs) < 4:
        crop = card[:20, :20]
    else:
        crop = card[max(0, ys.min() - 1) : ys.max() + 2, max(0, xs.min() - 1) : xs.max() + 2]
    zoom = cv2.resize(crop, (120, 120), interpolation=cv2.INTER_NEAREST)
    cv2.rectangle(zoom, (0, 0), (119, 18), (0, 0, 0), -1)
    cv2.putText(zoom, stem[:6], (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    cells.append(zoom)
rows = [np.hstack(cells[i : i + 8]) for i in range(0, len(cells), 8)]
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\icon_sheet.png", np.vstack(rows))
print("ok", len(cells))
