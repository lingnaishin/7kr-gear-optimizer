import cv2
import numpy as np
from pathlib import Path

card = cv2.imread(r"D:\Projects\7kr-gear-optimizer\data\thumbs\9b62d4e6878e43f8b29198dc05f35d4e.png")
print("card", card.shape)
hsv = cv2.cvtColor(card, cv2.COLOR_BGR2HSV)
h, w = card.shape[:2]
# print a grid of hue where saturation is high in the left half
print("left half saturated pixels")
for y in range(0, h, 2):
    bits = []
    for x in range(0, int(w * 0.45), 2):
        hh, s, v = [int(n) for n in hsv[y, x]]
        if s > 80 and v > 80:
            bits.append(f"{x},{y}:h{hh}")
    if bits:
        print(" ", " ".join(bits[:12]))

zoom = cv2.resize(card, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\thumb0.png", zoom)
