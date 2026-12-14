from PIL import Image
import winocr

paths = [
    r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg",
    r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg",
]

for p in paths:
    im = Image.open(p).convert("RGB")
    print("FILE", p, im.size)
    r = winocr.recognize_pil_sync(im, "en")
    print("TEXT", r.get("text"))
    for line in r.get("lines") or []:
        parts = []
        for w in line.get("words") or []:
            b = w.get("bounding_rect") or {}
            parts.append(
                "{}@{},{}".format(w.get("text"), int(b.get("x", 0)), int(b.get("y", 0)))
            )
        print(" | ".join(parts))
    print("=" * 40)
