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
    "tail": (78, 40, 11, 7),
}
out = r"D:\Projects\7kr-gear-optimizer\data\card_crops"

def runs(ink):
    cols = ink.sum(axis=0)
    spans = []
    start = None
    for i, c in enumerate(cols):
        if c > 0 and start is None:
            start = i
        if c == 0 and start is not None:
            spans.append((start, i))
            start = None
    if start is not None:
        spans.append((start, len(cols)))
    return spans

for thresh in (140, 160, 180, 200):
    print("THRESH", thresh)
    for name, (x, y, w, h) in boxes.items():
        gray = cv2.cvtColor(panel[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY)
        ink = gray >= thresh
        print(f"  {name:5} {runs(ink)}")
