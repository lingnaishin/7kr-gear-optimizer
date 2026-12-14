import cv2
from app.detect import find_cards
from app.ocr import read_text

image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg")
card = find_cards(image)[0]["image"]
print("shape", card.shape)
panel = card[:, int(card.shape[1] * 0.38) :]
gray = cv2.cvtColor(panel, cv2.COLOR_BGR2GRAY)
mask = (gray > 155).astype("uint8")
n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
boxes = []
for i in range(1, n):
    x, y, w, h, area = (int(v) for v in stats[i])
    if area >= 5 and h >= 3:
        boxes.append((x, y, w, h))
boxes.sort(key=lambda b: (b[1], b[0]))
vis = panel.copy()
for i, (x, y, w, h) in enumerate(boxes):
    crop = panel[y : y + h, x : x + w]
    text = read_text(crop)
    print(i, (x, y, w, h), repr(text))
    cv2.rectangle(vis, (x, y), (x + w, y + h), (0, 255, 0), 1)
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\wpanel.png", cv2.resize(vis, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST))
big = cv2.resize(card, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
cv2.imwrite(r"D:\Projects\7kr-gear-optimizer\data\card_crops\wcard.png", big)
