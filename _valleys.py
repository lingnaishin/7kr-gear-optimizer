import cv2
import numpy as np
from app.detect import find_cards

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = find_cards(image)[1]["image"]
panel = card[:, int(card.shape[1] * 0.40) :]
boxes = {
    "189": (30, 2, 13, 7),
    "1079": (70, 2, 19, 7),
    "16": (75, 15, 14, 6),
    "150": (30, 28, 13, 6),
    "8": (78, 28, 11, 6),
    "10": (28, 40, 15, 7),
    "5": (78, 40, 11, 7),
}
for name, (x, y, w, h) in boxes.items():
    crop = panel[y : y + h, x : x + w]
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    ink = gray > 150
    cols = ink.sum(axis=0)
    print(name, "".join(str(int(c)) if c < 10 else "X" for c in cols))
