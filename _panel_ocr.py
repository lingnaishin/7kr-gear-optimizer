import cv2
import winocr
from PIL import Image

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = image[94:150, 150:308]
panel = card[:, 62:]
# stretch contrast on the grayscale luminance but keep color for icons
lab = cv2.cvtColor(panel, cv2.COLOR_BGR2LAB)
l, a, b = cv2.split(lab)
l = cv2.normalize(l, None, 0, 255, cv2.NORM_MINMAX)
panel2 = cv2.cvtColor(cv2.merge([l, a, b]), cv2.COLOR_LAB2BGR)
big = cv2.resize(panel2, None, fx=6, fy=6, interpolation=cv2.INTER_CUBIC)
# extra sharpen
blur = cv2.GaussianBlur(big, (0, 0), 1.0)
sharp = cv2.addWeighted(big, 1.6, blur, -0.6, 0)
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\panel.png", sharp)
pil = Image.fromarray(cv2.cvtColor(sharp, cv2.COLOR_BGR2RGB))
text = winocr.recognize_pil_sync(pil, "en")
print("TEXT", text.get("text"))
for line in text.get("lines") or []:
    for w in line.get("words") or []:
        b = w.get("bounding_rect") or {}
        print(f"  {w.get('text')!r:10} @{int(b.get('x',0)):4},{int(b.get('y',0)):4} {int(b.get('width',0))}x{int(b.get('height',0))}")
