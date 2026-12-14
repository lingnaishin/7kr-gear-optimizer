import cv2
import numpy as np
import winocr
from PIL import Image
from app.detect import find_cards

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = find_cards(image)[1]["image"]
panel = card[:, int(card.shape[1] * 0.40) :]
boxes = [(75, 15, 14, 6), (30, 28, 13, 6), (78, 28, 11, 6), (28, 40, 15, 7), (78, 40, 11, 7)]


def variants(crop):
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    text = gray > 150
    ink = np.full(gray.shape, 255, np.uint8)
    ink[text] = 0
    big = cv2.resize(ink, None, fx=10, fy=10, interpolation=cv2.INTER_NEAREST)
    big = cv2.dilate(big, np.ones((3, 3), np.uint8))
    yield "ink", big
    # black text, thicker, more padding, and a slight blur to look like print
    soft = cv2.GaussianBlur(big, (3, 3), 0)
    yield "soft", soft
    color = cv2.resize(crop, None, fx=10, fy=10, interpolation=cv2.INTER_CUBIC)
    yield "color", cv2.cvtColor(color, cv2.COLOR_BGR2GRAY)


for box in boxes:
    x, y, w, h = box
    crop = panel[y : y + h, x : x + w]
    print("BOX", box)
    for name, img in variants(crop):
        if img.ndim == 2:
            rgb = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
        else:
            rgb = img
        pad = cv2.copyMakeBorder(rgb, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        text = (winocr.recognize_pil_sync(Image.fromarray(pad), "en").get("text") or "").strip()
        print(f"  {name}: {text!r}")
