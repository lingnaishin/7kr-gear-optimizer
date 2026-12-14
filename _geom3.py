from pathlib import Path

import cv2
import numpy as np

out = Path(r"D:\Projects\7kr-gear-optimizer\data\card_crops")

def boxes_for(path, tag):
    bgr = cv2.imread(str(path))
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    mask = ((s < 45) & (v > 42) & (v < 80)).astype(np.uint8) * 255
    mask[:100, :] = 0
    mask[345:, :] = 0
    mask[:, :45] = 0
    mask[:, 990:] = 0
    # close horizontally so a card's stat panel becomes one blob, but don't merge columns
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (15, 7)), iterations=1)
    opened = cv2.morphologyEx(closed, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 3)), iterations=1)
    cnts, _ = cv2.findContours(opened, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        area = cv2.contourArea(c)
        if 40 < w < 180 and 24 < h < 90 and area > 400:
            boxes.append((x, y, w, h, int(area)))
    boxes.sort(key=lambda b: (round(b[1] / 8), b[0]))
    print(tag, "n", len(boxes))
    for b in boxes:
        print(" ", b)
    vis = bgr.copy()
    for x, y, w, h, a in boxes:
        cv2.rectangle(vis, (x, y), (x + w, y + h), (0, 220, 0), 1)
    cv2.imwrite(str(out / f"{tag}_boxes.png"), vis)
    cv2.imwrite(str(out / f"{tag}_mask.png"), opened)
    # dump one enlarged card if we have one, expanding left to include the icon
    if boxes:
        x, y, w, h, a = boxes[0]
        # icon sits to the left of the gray stat panel
        x0 = max(0, x - int(h * 1.15))
        crop = bgr[max(0, y - 4) : y + h + 4, x0 : x + w + 2]
        zoom = cv2.resize(crop, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
        cv2.imwrite(str(out / f"{tag}_card0.png"), zoom)
        print(" card0 crop", crop.shape, "from", x0, y, "panel", x, y, w, h)

boxes_for(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg", "armor")
boxes_for(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg", "weapons")
