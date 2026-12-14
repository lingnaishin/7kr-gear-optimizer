import cv2
from app.detect import find_cards
from app.ocr import read_text
from app.read_card import _bright_boxes, _merge_boxes

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
card = find_cards(image)[1]["image"]
panel = card[:, int(card.shape[1] * 0.40) :]
boxes = _bright_boxes(panel)
print("card", card.shape, "boxes", boxes)
vis = panel.copy()
for i, (x, y, w, h) in enumerate(boxes):
    crop = panel[max(0, y - 1) : y + h + 2, max(0, x - 1) : x + w + 2]
    text = read_text(crop)
    print(i, (x, y, w, h), repr(text))
    cv2.rectangle(vis, (x, y), (x + w, y + h), (0, 255, 0), 1)
    big = cv2.resize(crop, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(fr"D:\Projects\7kr-gear-optimizer\data\card_crops\b{i}.png", big)
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\panel_boxes.png", cv2.resize(vis, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST))
