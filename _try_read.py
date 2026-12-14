import cv2
from app.detect import find_cards
from app.read_card import read_card

paths = [
    ("weapons", r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg"),
    ("armor", r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg"),
]
for label, path in paths:
    cards = find_cards(cv2.imread(path))
    print(f"\n== {label} {len(cards)} ==")
    for i, card in enumerate(cards):
        parsed = read_card(card["image"])
        bits = []
        for line in parsed["lines"]:
            bits.append(f"{line['kind'][0]}:{line['value']:g}{line['unit']}")
        print(f"{i:02d} +{parsed['enhance']} *{parsed['stars']} {' '.join(bits)}")
