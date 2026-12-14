import cv2
import winocr
from PIL import Image

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
crop = image[94:150, 148:312]
zoom = cv2.resize(crop, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\wide0.png", zoom)
pil = Image.fromarray(cv2.cvtColor(zoom, cv2.COLOR_BGR2RGB))
text = winocr.recognize_pil_sync(pil, "en")
print(text.get("text"))
for line in text.get("lines") or []:
    words = []
    for w in line.get("words") or []:
        b = w.get("bounding_rect") or {}
        words.append(f"{w.get('text')}@{int(b.get('x',0))},{int(b.get('y',0))} {int(b.get('width',0))}x{int(b.get('height',0))}")
    print(" | ".join(words))
