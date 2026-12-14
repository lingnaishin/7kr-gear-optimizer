import cv2
import numpy as np

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = image[94:150, 150:308]


def segments(crop, bright=165):
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    mask = (gray > bright).astype(np.uint8) * 255
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if h >= 3 and w >= 1 and cv2.contourArea(c) >= 4:
            boxes.append((x, y, w, h, int(cv2.contourArea(c))))
    boxes.sort(key=lambda b: b[0])
    return boxes


samples = {
    "189": (90, 1, 28, 12),
    "1079": (132, 1, 26, 12),
    "30": (124, 14, 32, 12),
    "4": (92, 26, 20, 12),
    "6": (138, 27, 18, 12),
    "12": (96, 39, 18, 12),
    "15": (136, 39, 22, 14),
}
for name, (x, y, w, h) in samples.items():
    crop = card[y : y + h, x : x + w]
    print(name, segments(crop))
