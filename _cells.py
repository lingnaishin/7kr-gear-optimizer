import re
import cv2
import winocr
from PIL import Image
from app.detect import find_cards

NUM = re.compile(r"\d")
image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
# rebuild a wider card from the first detected origin
cards = find_cards(image)
x, y, w, h = cards[0]["rect"]
card = image[y : y + h, x : x + w + 12]
card = cv2.resize(card, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
H, W = card.shape[:2]
print("up", W, H)
rows = [(0.00, 0.26), (0.26, 0.50), (0.50, 0.74), (0.74, 0.98)]
# main row is the second one; full width number on the right
panel_x = int(W * 0.40)
cache = {}


def ocr(crop):
    key = crop.tobytes()
    if key in cache:
        return cache[key]
    big = cv2.resize(crop, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    pad = cv2.copyMakeBorder(big, 16, 16, 16, 16, cv2.BORDER_CONSTANT, value=(30, 30, 30))
    pil = Image.fromarray(cv2.cvtColor(pad, cv2.COLOR_BGR2RGB))
    text = (winocr.recognize_pil_sync(pil, "en").get("text") or "").strip().replace("\n", " ")
    cache[key] = text
    return text

for ri, (y0, y1) in enumerate(rows):
    band = card[int(H * y0) : int(H * y1), panel_x:]
    if ri == 1:
        cells = [("main", band[:, int(band.shape[1] * 0.45) :])]
    else:
        mid = band.shape[1] // 2
        cells = [
            ("L", band[:, int(mid * 0.35) : mid]),
            ("R", band[:, mid + int(mid * 0.35) :]),
        ]
    for name, cell in cells:
        print(f"row {ri} {name:4} {ocr(cell)!r} size {cell.shape[1]}x{cell.shape[0]}")
