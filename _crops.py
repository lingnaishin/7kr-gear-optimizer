import cv2
from pathlib import Path
from app.detect import find_cards, _main_stat_bars, _pitches

out = Path(r"D:\Projects\7kr-gear-optimizer\data\card_crops")
image = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
bars = _main_stat_bars(image)
print("bars", len(bars), "pitch", _pitches(bars))
for b in sorted(bars, key=lambda t: (t[1], t[0]))[:8]:
    print(" bar", b)
cards = find_cards(image)
print("cards", len(cards))
for i, card in enumerate(cards[:6]):
    print(i, card["rect"])
    zoom = cv2.resize(card["image"], None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(str(out / f"det_{i}.png"), zoom)
