import cv2
import numpy as np
from pathlib import Path
from app.detect import find_cards

out = Path(r"D:\Projects\7kr-gear-optimizer\app\glyphs")
out.mkdir(parents=True, exist_ok=True)
for old in out.glob("*.png"):
    old.unlink()

weapons = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg")
armor = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
w_panel = find_cards(weapons)[0]["image"]
w_panel = w_panel[:, int(w_panel.shape[1] * 0.38) :]
a_panel = find_cards(armor)[1]["image"]
a_panel = a_panel[:, int(a_panel.shape[1] * 0.40) :]


def save(panel, box, name, thresh=155):
    x, y, w, h = box
    gray = cv2.cvtColor(panel[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY)
    ink = (gray >= thresh).astype(np.uint8) * 255
    ys, xs = np.where(ink > 0)
    if len(ys) == 0:
        print("empty", name, box)
        return
    tight = ink[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    cv2.imwrite(str(out / f"{name}.png"), tight)
    print(name, tight.shape, "from", box)


# Weapon card 0, read by eye: 304, 28%, 15%, 5%, 15%, 100.
save(w_panel, (74, 2, 4, 7), "3_a")
save(w_panel, (79, 2, 4, 7), "0_a")
save(w_panel, (84, 2, 4, 6), "4_a")
save(w_panel, (73, 15, 4, 6), "2_a")
save(w_panel, (78, 15, 4, 6), "8_a")
save(w_panel, (82, 15, 6, 6), "pct_a")
save(w_panel, (27, 28, 3, 6), "1_a")
save(w_panel, (31, 28, 3, 6), "5_a")
save(w_panel, (77, 28, 4, 6), "5_b")
save(w_panel, (75, 40, 3, 7), "1_f")


def save_runs(panel, box, labels, thresh):
    x, y, w, h = box
    gray = cv2.cvtColor(panel[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY)
    ink = gray >= thresh
    cols = ink.sum(axis=0)
    spans = []
    start = None
    for i, c in enumerate(list(cols) + [0]):
        if c > 0 and start is None:
            start = i
        if c == 0 and start is not None:
            spans.append((start, i))
            start = None
    print("runs", labels, spans)
    for (a, b), label in zip(spans, labels):
        if label == "skip" or b - a < 2:
            continue
        glyph = ink[:, a:b].astype(np.uint8) * 255
        ys, xs = np.where(glyph > 0)
        if len(ys) == 0:
            continue
        tight = glyph[ys.min() : ys.max() + 1]
        cv2.imwrite(str(out / f"{label}.png"), tight)
        print(" ", label, tight.shape)


save_runs(a_panel, (30, 2, 13, 7), ["1_c", "8_b", "9_a"], 165)
save_runs(a_panel, (75, 15, 14, 6), ["1_d", "6_a", "pct_b"], 160)
save_runs(a_panel, (78, 28, 11, 6), ["8_c", "pct_c"], 160)
save_runs(a_panel, (70, 2, 19, 7), ["1_e", "skip", "0_b", "7_a", "9_b"], 175)
print("files", sorted(p.name for p in out.glob('*.png')))
