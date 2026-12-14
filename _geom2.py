from pathlib import Path

import cv2
import numpy as np

src = Path(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
bgr = cv2.imread(str(src))
gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
roi = gray[100:340, 50:980]
print("roi mean", roi.mean(), "std", roi.std())
# threshold card fill: brighter than the well (~30) but not icons
mask = cv2.inRange(gray, 48, 78)
mask[:95, :] = 0
mask[350:, :] = 0
mask[:, :40] = 0
mask[:, 990:] = 0
kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 5))
closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
cnts, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
boxes = []
for c in cnts:
    x, y, w, h = cv2.boundingRect(c)
    if w > 70 and h > 28:
        boxes.append((x, y, w, h, int(cv2.contourArea(c))))
boxes.sort(key=lambda b: (b[1], b[0]))
print("boxes", len(boxes))
for b in boxes:
    print(b)

out = Path(r"D:\Projects\7kr-gear-optimizer\data\card_crops")
vis = bgr.copy()
for i, (x, y, w, h, a) in enumerate(boxes):
    cv2.rectangle(vis, (x, y), (x + w, y + h), (0, 255, 0), 1)
cv2.imwrite(str(out / "armor_boxes.png"), vis)
cv2.imwrite(str(out / "armor_mask.png"), closed)

# weapons too
src2 = Path(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg")
bgr2 = cv2.imread(str(src2))
gray2 = cv2.cvtColor(bgr2, cv2.COLOR_BGR2GRAY)
mask2 = cv2.inRange(gray2, 48, 78)
mask2[:95, :] = 0
mask2[350:, :] = 0
closed2 = cv2.morphologyEx(mask2, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (7, 5)), iterations=2)
cnts, _ = cv2.findContours(closed2, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
boxes2 = []
for c in cnts:
    x, y, w, h = cv2.boundingRect(c)
    if w > 70 and h > 28:
        boxes2.append((x, y, w, h))
boxes2.sort(key=lambda b: (b[1], b[0]))
print("weapon boxes", len(boxes2))
for b in boxes2:
    print(b)
vis2 = bgr2.copy()
for x, y, w, h in boxes2:
    cv2.rectangle(vis2, (x, y), (x + w, y + h), (0, 255, 0), 1)
cv2.imwrite(str(out / "weapon_boxes.png"), vis2)
