import base64
import cv2
from pathlib import Path
from app.debug_read import describe_image
from app.detect import find_cards

single = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-2d67dec7-7320-4162-a05b-22a59b8e1ab6.png")
full = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-7b0afd80-8d94-4aa7-ba64-affa93d91ed7.jpg")
cards = find_cards(full)
crop = cards[0]["image"]

for name, image in (("single", single), ("crop", crop)):
    result = describe_image(image)
    print(name, "count", result["count"], "source", result["source"], "slots", len(result["cards"][0]["slots"]) if result["cards"] else 0)
    raw = result["cards"][0]["preview"].split(",", 1)[1]
    path = Path("data/card_crops") / f"_slot_{name}.png"
    path.write_bytes(base64.b64decode(raw))
    print(" wrote", path)
