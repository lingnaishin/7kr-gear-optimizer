import cv2
import winocr
from PIL import Image

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = image[94:150, 150:308]
# hand boxes around the four rows of the stat panel, two columns
# measured roughly from glyph x clusters: left numbers start ~90, right ~130
rows = [(0, 14), (14, 27), (27, 39), (39, 54)]
cols = [(88, 128), (128, 158)]
for ri, (y0, y1) in enumerate(rows):
    for ci, (x0, x1) in enumerate(cols):
        crop = card[y0:y1, x0:x1]
        big = cv2.resize(crop, None, fx=10, fy=10, interpolation=cv2.INTER_CUBIC)
        pil = Image.fromarray(cv2.cvtColor(big, cv2.COLOR_BGR2RGB))
        text = (winocr.recognize_pil_sync(pil, "en").get("text") or "").replace("\n", " ")
        print(f"r{ri}c{ci} {text!r} shape {crop.shape}")
