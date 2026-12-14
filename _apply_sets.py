"""Fill set names on gear already saved, when the badge matches a known icon."""
import sqlite3
from pathlib import Path

import cv2

from app.sets import identify_set

root = Path(r"D:\Projects\7kr-gear-optimizer")
db = sqlite3.connect(root / "data" / "inventory.db")
db.row_factory = sqlite3.Row
rows = db.execute("SELECT id, art_id, set_id FROM gear").fetchall()
filled = 0
for row in rows:
    if row["set_id"]:
        continue
    card = cv2.imread(str(root / "data" / "thumbs" / f"{row['id']}.png"))
    if card is None:
        print("missing", row["id"])
        continue
    set_id = identify_set(card)
    print(row["id"][:8], set_id or "-")
    if not set_id:
        continue
    db.execute("UPDATE gear SET set_id = ? WHERE id = ? AND (set_id IS NULL OR set_id = '')", (set_id, row["id"]))
    db.execute(
        "UPDATE arts SET set_id = ? WHERE art_id = ? AND (set_id IS NULL OR set_id = '')",
        (set_id, row["art_id"]),
    )
    filled += 1
db.commit()
print("filled", filled, "of", len(rows))
