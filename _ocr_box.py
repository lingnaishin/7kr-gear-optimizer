import cv2
import winocr
from PIL import Image

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = image[94:150, 150:308]
boxes = [
    ("189", (90, 1, 30, 12)),
    ("1079", (130, 1, 28, 12)),
    ("30", (125, 14, 30, 12)),
    ("4", (90, 26, 22, 12)),
    ("6", (136, 26, 22, 12)),
    ("12", (90, 38, 24, 14)),
    ("15", (132, 38, 26, 14)),
    ("plus", (55, 28, 36, 16)),
]


def preps(crop):
    big = cv2.resize(crop, None, fx=12, fy=12, interpolation=cv2.INTER_CUBIC)
    yield "color", big
    gray = cv2.cvtColor(big, cv2.COLOR_BGR2GRAY)
    _, th = cv2.threshold(gray, 140, 255, cv2.THRESH_BINARY)
    if th.mean() < 127:
        th = 255 - th
    yield "bin", cv2.cvtColor(th, cv2.COLOR_GRAY2BGR)
    # keep only bright pixels, draw them black on white
    bright = (gray > 160).astype("uint8") * 255
    canvas = 255 - bright
    yield "ink", cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR)


for name, (x, y, w, h) in boxes:
    crop = card[y : y + h, x : x + w]
    print("==", name)
    for label, img in preps(crop):
        padded = cv2.copyMakeBorder(img, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        pil = Image.fromarray(cv2.cvtColor(padded, cv2.COLOR_BGR2RGB))
        text = (winocr.recognize_pil_sync(pil, "en").get("text") or "").strip().replace("\n", " ")
        print(f"  {label}: {text!r}")
