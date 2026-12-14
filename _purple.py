import cv2
import numpy as np

bgr = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
print("sample bar")
for y in range(104, 120):
    vals = []
    for x in range(230, 310, 8):
        vals.append(tuple(int(v) for v in hsv[y, x]))
    print(y, vals[:6])

# try a few purple ranges and count contours
ranges = [
    ("wide", (110, 40, 60), (160, 255, 255)),
    ("mid", (120, 60, 80), (155, 255, 255)),
    ("blue", (100, 50, 70), (135, 255, 255)),
]
for name, lo, hi in ranges:
    mask = cv2.inRange(hsv, np.array(lo), np.array(hi))
    mask[:80, :] = 0
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if w > 25 and h >= 2:
            boxes.append((x, y, w, h))
    print(name, "blobs", len(boxes))
    boxes.sort(key=lambda b: (b[1], b[0]))
    for b in boxes[:8]:
        print("  ", b)
