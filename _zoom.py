import cv2
import numpy as np
from pathlib import Path

src = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-3d39c5bd-eb24-47c1-983f-ad9724a34339.png")
boxes = [
    ("vanguard", 388, 73, 34, 34),
    ("bounty", 727, 73, 33, 34),
    ("paladin", 51, 133, 33, 33),
    ("gatekeeper", 387, 132, 35, 33),
    ("guardian", 720, 128, 40, 40),
    ("assassin", 50, 189, 34, 34),
    ("avenger", 388, 191, 34, 32),
    ("spellweaver", 727, 190, 33, 33),
    ("orchestrator", 51, 248, 33, 33),
]
sheet = []
for name, x, y, w, h in boxes:
    crop = cv2.resize(src[y : y + h, x : x + w], (96, 96), interpolation=cv2.INTER_NEAREST)
    cv2.putText(crop, name[:4], (2, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    sheet.append(crop)
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\set_sheet.png", np.hstack(sheet))

out = Path(r"D:\Projects\7kr-gear-optimizer\data\card_crops\badges")
out.mkdir(exist_ok=True)
for path in sorted(Path(r"D:\Projects\7kr-gear-optimizer\data\thumbs").glob("*.png"))[:8]:
    card = cv2.imread(str(path))
    h, w = card.shape[:2]
    badge = card[int(h * 0.42) : int(h * 0.80), : int(w * 0.30)]
    cv2.imwrite(str(out / f"{path.name[:8]}.png"), cv2.resize(badge, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST))
print("wrote", len(list(out.glob('*.png'))))
