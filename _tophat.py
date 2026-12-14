import cv2
import numpy as np
import winocr
from PIL import Image

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = image[94:150, 150:308]
gray = cv2.cvtColor(card, cv2.COLOR_BGR2GRAY)
kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
hat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, kernel)
_, mask = cv2.threshold(hat, 28, 255, cv2.THRESH_BINARY)
mask[:, :60] = 0
mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((2, 2), np.uint8))
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\hat.png", cv2.resize(mask, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST))
cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
boxes = []
for c in cnts:
    x, y, w, h = cv2.boundingRect(c)
    if h >= 4 and w >= 3 and cv2.contourArea(c) >= 6:
        boxes.append((x, y, w, h))
boxes.sort(key=lambda b: (b[1] // 6, b[0]))
# merge boxes on the same row with a small gap
merged = []
for box in boxes:
    if merged:
        px, py, pw, ph = merged[-1]
        same_row = abs((py + ph / 2) - (box[1] + box[3] / 2)) < 5
        gap = box[0] - (px + pw)
        if same_row and 0 <= gap <= 4:
            nx = px
            ny = min(py, box[1])
            nw = box[0] + box[2] - px
            nh = max(py + ph, box[1] + box[3]) - ny
            merged[-1] = (nx, ny, nw, nh)
            continue
    merged.append(box)
print("merged", len(merged))
for x, y, w, h in merged:
    crop = card[max(0, y - 1) : y + h + 1, max(0, x - 1) : x + w + 2]
    big = cv2.resize(crop, None, fx=8, fy=8, interpolation=cv2.INTER_CUBIC)
    pad = cv2.copyMakeBorder(big, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=(40, 40, 40))
    pil = Image.fromarray(cv2.cvtColor(pad, cv2.COLOR_BGR2RGB))
    text = (winocr.recognize_pil_sync(pil, "en").get("text") or "").strip().replace("\n", " ")
    print(f"{x:3d},{y:3d} {w:2d}x{h:<2d} {text!r}")
