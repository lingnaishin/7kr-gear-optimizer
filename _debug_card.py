import cv2
import numpy as np
import winocr
from app.detect import find_cards
from app.read_card import prepare_for_ocr

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = find_cards(image)[0]["image"]
# widen experiment
h, w = card.shape[:2]
print("card", w, h, "mean", card.mean())
hsv = cv2.cvtColor(card, cv2.COLOR_BGR2HSV)
color = ((hsv[:, :, 1] > 70) & (hsv[:, :, 2] > 70)).astype(np.uint8) * 255
print("color pixels", int(color.sum() / 255))
cnts, _ = cv2.findContours(color, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
print("color contours", len(cnts))
for c in cnts:
    x, y, bw, bh = cv2.boundingRect(c)
    if bw * bh > 6:
        print(" ", x, y, bw, bh)

# star row
print("bottom-left hue sample")
region = hsv[int(h * 0.75) :, : int(w * 0.5)]
print(" starlike", int(((region[:, :, 0] > 10) & (region[:, :, 0] < 45) & (region[:, :, 1] > 80)).sum()))

# OCR whole card upscaled without threshold
big = cv2.resize(card, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
rgb = cv2.cvtColor(big, cv2.COLOR_BGR2RGB)
from PIL import Image
pil = Image.fromarray(rgb)
text = winocr.recognize_pil_sync(pil, "en")
print("WHOLE", text.get("text"))
for line in text.get("lines") or []:
    print(" ", line.get("text"))

# green enhance
enh = card[int(h * 0.45) : int(h * 0.78), int(w * 0.22) : int(w * 0.48)]
print("enhance crop", enh.shape)
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\enh.png", cv2.resize(enh, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST))
print("ENH", winocr.recognize_pil_sync(prepare_for_ocr(enh), "en").get("text"))
print("ENH raw", winocr.recognize_pil_sync(Image.fromarray(cv2.cvtColor(cv2.resize(enh, None, fx=6, fy=6), cv2.COLOR_BGR2RGB)), "en").get("text"))
