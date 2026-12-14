"""Find gear-card rectangles and OCR each one, upscaled."""
from pathlib import Path

import cv2
import numpy as np
import winocr
from PIL import Image

paths = [
    ("weapons", r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg"),
    ("armor", r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg"),
]
out = Path(r"D:\Projects\7kr-gear-optimizer\data\card_crops")
out.mkdir(parents=True, exist_ok=True)

for label, p in paths:
    bgr = cv2.imread(p)
    h, w = bgr.shape[:2]
    print(label, w, h)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    # Cards are lighter than the inventory well. Keep the inventory band.
    band = gray[80:360, 40:990]
    # edges
    blur = cv2.GaussianBlur(band, (3, 3), 0)
    edges = cv2.Canny(blur, 40, 120)
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)
    cnts, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in cnts:
        x, y, bw, bh = cv2.boundingRect(c)
        if 120 < bw < 220 and 40 < bh < 80:
            boxes.append((x + 40, y + 80, bw, bh))
    boxes.sort(key=lambda b: (b[1] // 10, b[0]))
    print(" boxes", len(boxes))
    # Also print a brightness profile of a horizontal slice to locate columns.
    row = gray[130, 40:990]
    # print runs of brighter pixels
    bright = row > 45
    runs = []
    start = None
    for i, v in enumerate(bright):
        if v and start is None:
            start = i
        if not v and start is not None:
            if i - start > 30:
                runs.append((start + 40, i + 40))
            start = None
    print(" bright runs y130", runs[:12], "count", len(runs))

    # Save a zoomed strip of the first card row for visual read.
    strip = bgr[95:175, 45:1000]
    zoom = cv2.resize(strip, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    cv2.imwrite(str(out / f"{label}_row1.png"), zoom)
    strip2 = bgr[175:255, 45:1000]
    zoom2 = cv2.resize(strip2, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    cv2.imwrite(str(out / f"{label}_row2.png"), zoom2)

    # OCR the upscaled first row
    rgb = cv2.cvtColor(zoom, cv2.COLOR_BGR2RGB)
    im = Image.fromarray(rgb)
    r = winocr.recognize_pil_sync(im, "en")
    print(" ROW1", r.get("text"))
    for line in r.get("lines") or []:
        parts = []
        for word in line.get("words") or []:
            b = word.get("bounding_rect") or {}
            parts.append("{}@{},{}".format(word.get("text"), int(b.get("x", 0)), int(b.get("y", 0))))
        print("  ", " | ".join(parts))
