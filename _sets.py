import cv2
import numpy as np
from pathlib import Path

src = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-3d39c5bd-eb24-47c1-983f-ad9724a34339.png")
print("set image", src.shape)
hsv = cv2.cvtColor(src, cv2.COLOR_BGR2HSV)
# magenta icons
mask = cv2.inRange(hsv, np.array((140, 40, 80)), np.array((175, 255, 255)))
mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
boxes = []
for c in cnts:
    x, y, w, h = cv2.boundingRect(c)
    if 8 < w < 80 and 8 < h < 80:
        boxes.append((x, y, w, h))
boxes.sort(key=lambda b: (b[1] // 20, b[0]))
print("icons", len(boxes))
out = Path(r"D:\Projects\7kr-gear-optimizer\data\card_crops")
out.mkdir(parents=True, exist_ok=True)
for i, (x, y, w, h) in enumerate(boxes):
    pad = 2
    crop = src[max(0, y - pad): y + h + pad, max(0, x - pad): x + w + pad]
    zoom = cv2.resize(crop, None, fx=6, fy=6, interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(str(out / f"set_{i}.png"), zoom)
    print(i, x, y, w, h)
