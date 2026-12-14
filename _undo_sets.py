import sqlite3
from pathlib import Path

db = sqlite3.connect(Path(r"D:\Projects\7kr-gear-optimizer\data\inventory.db"))
db.row_factory = sqlite3.Row
rows = db.execute("SELECT id, art_id, set_id FROM gear WHERE set_id IS NOT NULL AND set_id != ''").fetchall()
for row in rows:
    print("clear", row["id"][:8], row["set_id"])
    db.execute("UPDATE gear SET set_id = '' WHERE id = ?", (row["id"],))
    db.execute("UPDATE arts SET set_id = NULL WHERE art_id = ?", (row["art_id"],))
db.commit()
print("cleared", len(rows))
