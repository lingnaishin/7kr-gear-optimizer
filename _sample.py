import cv2
import numpy as np

bgr = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
# print a coarse grid
for y in range(105, 175, 8):
    row = []
    for x in range(150, 340, 12):
        h, s, v = hsv[y, x]
        row.append(f"{int(v):3d}/{int(s):2d}")
    print(f"y{y:3d}", " ".join(row))
