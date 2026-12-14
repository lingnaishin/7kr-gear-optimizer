"""Measure gear-card geometry on the sample screenshots."""
from pathlib import Path

import cv2
import numpy as np

src = Path(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
bgr = cv2.imread(str(src))
h, w = bgr.shape[:2]
hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
print("size", w, h)

# Inventory panel sits under the tabs. Sample a few pixels.
for name, x, y in [("tab", 80, 68), ("gap", 120, 100), ("card?", 230, 140), ("icon?", 80, 140), ("well", 500, 200)]:
    print(name, x, y, "bgr", bgr[y, x].tolist(), "gray", int(gray[y, x]))

# Horizontal projection of edges inside the grid band.
band = gray[90:350, 30:990]
sx = cv2.Sobel(band, cv2.CV_32F, 1, 0, ksize=3)
col = np.abs(sx).mean(axis=0)
# peaks
peaks = []
for i in range(1, len(col) - 1):
    if col[i] > 18 and col[i] >= col[i - 1] and col[i] >= col[i + 1]:
        if not peaks or i - peaks[-1] > 8:
            peaks.append(i)
print("x peaks", [p + 30 for p in peaks])

sy = cv2.Sobel(band, cv2.CV_32F, 0, 1, ksize=3)
row = np.abs(sy).mean(axis=1)
rpeaks = []
for i in range(1, len(row) - 1):
    if row[i] > 12 and row[i] >= row[i - 1] and row[i] >= row[i + 1]:
        if not rpeaks or i - rpeaks[-1] > 6:
            rpeaks.append(i)
print("y peaks", [p + 90 for p in rpeaks])

out = Path(r"D:\Projects\7kr-gear-optimizer\data\card_crops")
# Save a contrast-stretched full inventory for eyeballing coordinates.
vis = cv2.resize(bgr[80:360, 40:1000], None, fx=1.6, fy=1.6, interpolation=cv2.INTER_NEAREST)
cv2.imwrite(str(out / "armor_grid.png"), vis)
