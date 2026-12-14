import cv2
import numpy as np

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = image[94:150, 150:308]
crops = {
    "189": card[1:13, 92:118],
    "1079": card[1:13, 132:156],
    "30": card[14:26, 124:154],
    "4": card[26:38, 92:114],
    "6": card[27:39, 136:156],
    "12": card[39:52, 96:116],
    "15": card[39:53, 134:156],
}
out = r"D:\Projects\7kr-gear-optimizer\data\card_crops"

def mask_of(crop):
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    hat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)))
    _, th = cv2.threshold(hat, 20, 255, cv2.THRESH_BINARY)
    return th

for name, crop in crops.items():
    th = mask_of(crop)
    cols = (th > 0).sum(axis=0)
    print(name, "w", crop.shape[1], "cols", "".join("#" if c > 1 else "." for c in cols), cols.tolist())
    cv2.imwrite(fr"{out}\m_{name}.png", cv2.resize(th, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST))
