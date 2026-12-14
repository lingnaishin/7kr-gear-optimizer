import cv2
import numpy as np
import winocr
from PIL import Image

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
# one full card with a little extra on the right, stop before the next icon
card = image[94:150, 150:308]
gray = cv2.cvtColor(card, cv2.COLOR_BGR2GRAY)
print("card", card.shape)
mask = (gray > 165).astype(np.uint8) * 255
# keep the stat panel
mask[:, :62] = 0
mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((2, 3), np.uint8))
cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
boxes = []
for c in cnts:
    x, y, w, h = cv2.boundingRect(c)
    if h >= 3 and w >= 3:
        boxes.append((x, y, w, h))
boxes.sort(key=lambda b: (b[1] // 8, b[0]))
print("glyphs", len(boxes))
vis = card.copy()
for i, (x, y, w, h) in enumerate(boxes):
    cv2.rectangle(vis, (x, y), (x + w, y + h), (0, 255, 0), 1)
    crop = card[max(0, y - 1) : y + h + 1, max(0, x - 1) : x + w + 1]
    big = cv2.resize(crop, None, fx=8, fy=8, interpolation=cv2.INTER_CUBIC)
    # dark text on white
    g = cv2.cvtColor(big, cv2.COLOR_BGR2GRAY)
    _, th = cv2.threshold(g, 150, 255, cv2.THRESH_BINARY)
    if th.mean() < 127:
        th = 255 - th
    th = cv2.copyMakeBorder(th, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    pil = Image.fromarray(cv2.cvtColor(th, cv2.COLOR_GRAY2RGB))
    text = (winocr.recognize_pil_sync(pil, "en").get("text") or "").strip()
    print(f"{i:02d} {x:3d},{y:3d} {w:2d}x{h:<2d} {text!r}")
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\glyphs.png", cv2.resize(vis, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST))
