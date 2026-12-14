import cv2

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = image[94:150, 150:308]
boxes = {
    "189": (90, 1, 30, 12),
    "1079": (130, 1, 28, 12),
    "30": (120, 13, 38, 14),
    "4": (88, 25, 28, 14),
    "6": (132, 25, 26, 14),
    "12": (88, 37, 28, 16),
    "15": (128, 37, 30, 16),
    "plus": (48, 26, 42, 18),
}
base = r"D:\Projects\7kr-gear-optimizer\data\card_crops"
for name, (x, y, w, h) in boxes.items():
    crop = card[y : y + h, x : x + w]
    big = cv2.resize(crop, None, fx=10, fy=10, interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(fr"{base}\n_{name}.png", big)
print("card", card.shape)
