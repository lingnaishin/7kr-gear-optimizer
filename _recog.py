import cv2
from app.detect import find_cards
from app.digits import read_glyphs

weapons = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg")
armor = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")

def show(label, image, index):
    card = find_cards(image)[index]["image"]
    panel = card[:, int(card.shape[1] * 0.38) :]
    gray = cv2.cvtColor(panel, cv2.COLOR_BGR2GRAY)
    mask = (gray > 155).astype("uint8")
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    boxes = []
    for i in range(1, n):
        x, y, w, h, area = (int(v) for v in stats[i])
        if h >= 4 and 2 <= w <= 22 and area >= 6:
            boxes.append((x, y, w, h))
    boxes.sort(key=lambda b: (round(b[1] / 8), b[0]))
    print("==", label)
    for x, y, w, h in boxes:
        crop = panel[max(0, y - 1) : y + h + 1, max(0, x - 1) : x + w + 1]
        text, score = read_glyphs(crop)
        print(f"  {x:3},{y:3} {w:2}x{h:<2} {text!r:8} {score:.2f}")

show("weapon0", weapons, 0)
show("armor1", armor, 1)
