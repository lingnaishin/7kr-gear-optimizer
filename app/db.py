"""Local inventory. Gear images stay on disk; stats stay in SQLite."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from app.catalog import DATA, SPLIT_STATS, attack_kind
from app.duplicates import has_compared_stats, normalize_stat, same_equipment
from app.icon_match import match_stat
from app.read_card import image_id

THUMBS = DATA / "thumbs"
ICONS = DATA / "icons"
ARTS = DATA / "arts"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fingerprint(image: np.ndarray) -> str:
    gray = cv2.cvtColor(cv2.resize(image, (17, 16), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    bits = gray[:, 1:] > gray[:, :-1]
    return "".join("1" if bit else "0" for bit in bits.flatten())


class Store:
    def __init__(self, path: Path | None = None):
        DATA.mkdir(parents=True, exist_ok=True)
        for folder in (THUMBS, ICONS, ARTS):
            folder.mkdir(parents=True, exist_ok=True)
        self.path = path or (DATA / "inventory.db")
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS gear (
                id TEXT PRIMARY KEY,
                slot TEXT NOT NULL,
                set_id TEXT,
                attack_type TEXT,
                stars INTEGER,
                enhance INTEGER,
                art_id TEXT,
                fingerprint TEXT,
                quantity INTEGER NOT NULL DEFAULT 1,
                lines_json TEXT NOT NULL,
                assigned_to TEXT,
                review INTEGER NOT NULL DEFAULT 0,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS icons (
                icon_id TEXT PRIMARY KEY,
                stat_id TEXT
            )
            """
        )
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS arts (
                art_id TEXT PRIMARY KEY,
                set_id TEXT,
                attack_type TEXT
            )
            """
        )
        self._db.commit()

    def ingest(self, slot: str, parsed: dict, card: np.ndarray, quantity: int = 1) -> dict:
        token = fingerprint(card)
        with self._lock:
            match = self._same_piece(slot, parsed)
            if match is not None:
                changed = False
                if quantity > match["quantity"]:
                    self._db.execute("UPDATE gear SET quantity = ?, updated_at = ? WHERE id = ?", (quantity, _now(), match["id"]))
                    changed = True
                if self._fill_set(match["id"], parsed.get("set_id") or ""):
                    changed = True
                if changed:
                    self._db.commit()
                return {"status": "duplicate", "id": match["id"]}
            gear_id = uuid.uuid4().hex
            art_id = parsed["art_id"]
            self._write_image(THUMBS / f"{gear_id}.png", card)
            self._write_image(ARTS / f"{art_id}.png", parsed["artwork"])
            lines = []
            base_kind = ""
            for line in parsed["lines"]:
                if line.get("value") is None:
                    continue
                icon_id = line.get("icon_id") or ""
                icon = line.get("icon")
                if icon_id and icon is not None:
                    self._write_image(ICONS / f"{icon_id}.png", icon)
                unit = "%" if line.get("unit") == "%" else ""
                kind = line.get("kind") or "sub"
                # A confirmed read already names the stat. Matching the icon again
                # would replace that name with a different guess.
                if "stat" in line:
                    stat = normalize_stat(kind, line.get("stat") or "", unit)
                else:
                    stat = normalize_stat(kind, match_stat(icon) or "", unit) if icon is not None else ""
                if kind == "base" and not base_kind:
                    base_kind = attack_kind(stat)
                if icon_id:
                    self._db.execute(
                        """
                        INSERT INTO icons (icon_id, stat_id) VALUES (?, ?)
                        ON CONFLICT(icon_id) DO UPDATE SET stat_id = excluded.stat_id
                        WHERE icons.stat_id IS NULL OR icons.stat_id = ''
                        """,
                        (icon_id, stat or None),
                    )
                lines.append(
                    {
                        "kind": kind,
                        "place": line.get("place") or "",
                        "value": line["value"],
                        "unit": unit,
                        "icon_id": icon_id,
                        "text": line.get("text") or "",
                        "stat": stat,
                    }
                )
            self._db.execute("INSERT OR IGNORE INTO arts (art_id, set_id, attack_type) VALUES (?, NULL, NULL)", (art_id,))
            scanned_set = parsed.get("set_id") or ""
            if scanned_set:
                self._db.execute(
                    "UPDATE arts SET set_id = ? WHERE art_id = ? AND (set_id IS NULL OR set_id = '')",
                    (scanned_set, art_id),
                )
            scanned_type = parsed.get("attack_type") or base_kind or ""
            if scanned_type in ("physical", "magic"):
                self._db.execute(
                    "UPDATE arts SET attack_type = ? WHERE art_id = ? AND (attack_type IS NULL OR attack_type = '')",
                    (scanned_type, art_id),
                )
            art = self._db.execute("SELECT set_id, attack_type FROM arts WHERE art_id = ?", (art_id,)).fetchone()
            self._db.execute(
                """
                INSERT INTO gear (
                    id, slot, set_id, attack_type, stars, enhance, art_id, fingerprint,
                    quantity, lines_json, assigned_to, review, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?)
                """,
                (
                    gear_id,
                    slot,
                    art["set_id"] if art else None,
                    art["attack_type"] if art else None,
                    parsed.get("stars") or 0,
                    parsed.get("enhance"),
                    art_id,
                    token,
                    quantity,
                    json.dumps(lines),
                    1 if parsed.get("review") or parsed.get("enhance") is None else 0,
                    _now(),
                    _now(),
                ),
            )
            self._db.commit()
            return {"status": "added", "id": gear_id}

    def _fill_set(self, gear_id: str, set_id: str) -> bool:
        if not set_id:
            return False
        row = self._db.execute("SELECT set_id, art_id FROM gear WHERE id = ?", (gear_id,)).fetchone()
        if row is None or row["set_id"]:
            return False
        self._db.execute("UPDATE gear SET set_id = ?, updated_at = ? WHERE id = ?", (set_id, _now(), gear_id))
        self._db.execute(
            "UPDATE arts SET set_id = ? WHERE art_id = ? AND (set_id IS NULL OR set_id = '')",
            (set_id, row["art_id"]),
        )
        return True

    def _same_piece(self, slot: str, parsed: dict):
        """A saved piece with the same set, type, main stat, and four substats."""
        set_id = parsed.get("set_id") or ""
        art_id = parsed.get("art_id") or ""
        if not set_id and art_id:
            art = self._db.execute("SELECT set_id FROM arts WHERE art_id = ?", (art_id,)).fetchone()
            set_id = (art["set_id"] if art else "") or ""
        incoming = {
            "slot": slot,
            "set_id": set_id,
            "lines": [self._prepared_line(line) for line in parsed.get("lines") or []],
        }
        if not has_compared_stats(incoming):
            return None
        rows = self._db.execute("SELECT * FROM gear WHERE slot = ?", (slot,)).fetchall()
        for row in rows:
            if same_equipment(incoming, self._gear(row)):
                return row
        return None

    def _prepared_line(self, line: dict) -> dict:
        unit = "%" if line.get("unit") == "%" else ""
        kind = line.get("kind") or "sub"
        stat = self._stat_for_icon(line.get("icon_id") or "", unit) or (line.get("stat") or "")
        return {
            "kind": kind,
            "place": line.get("place") or "",
            "value": line.get("value"),
            "unit": unit,
            "stat": normalize_stat(kind, stat, unit),
            "icon_id": line.get("icon_id") or "",
        }

    def list_gear(self) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT * FROM gear ORDER BY created_at DESC").fetchall()
            return [self._gear(row) for row in rows]

    def update_gear(self, gear_id: str, fields: dict) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM gear WHERE id = ?", (gear_id,)).fetchone()
            if row is None:
                return None
            lines = fields.get("lines", json.loads(row["lines_json"]))
            clean = []
            for line in lines:
                clean.append(
                    {
                        "kind": line.get("kind") or "sub",
                        "place": line.get("place") or "",
                        "value": float(line["value"]),
                        "unit": "%" if line.get("unit") == "%" else "",
                        "icon_id": line.get("icon_id") or "",
                        "text": line.get("text") or "",
                        "stat": line.get("stat") or "",
                    }
                )
            self._db.execute(
                """
                UPDATE gear SET slot = ?, set_id = ?, attack_type = ?, stars = ?, enhance = ?,
                    lines_json = ?, assigned_to = ?, review = 0, updated_at = ?
                WHERE id = ?
                """,
                (
                    fields.get("slot") or row["slot"],
                    fields.get("set_id") or "",
                    fields.get("attack_type") or "",
                    int(fields.get("stars") if fields.get("stars") is not None else row["stars"] or 0),
                    fields.get("enhance") if "enhance" in fields else row["enhance"],
                    json.dumps(clean),
                    fields.get("assigned_to") if "assigned_to" in fields else (row["assigned_to"] or ""),
                    _now(),
                    gear_id,
                ),
            )
            if fields.get("set_id"):
                self._db.execute("UPDATE arts SET set_id = ? WHERE art_id = ?", (fields["set_id"], row["art_id"]))
            if fields.get("attack_type"):
                self._db.execute("UPDATE arts SET attack_type = ? WHERE art_id = ?", (fields["attack_type"], row["art_id"]))
            self._db.commit()
            fresh = self._db.execute("SELECT * FROM gear WHERE id = ?", (gear_id,)).fetchone()
            return self._gear(fresh)

    def delete_gear(self, gear_id: str) -> bool:
        with self._lock:
            cursor = self._db.execute("DELETE FROM gear WHERE id = ?", (gear_id,))
            self._db.commit()
            thumb = THUMBS / f"{gear_id}.png"
            if thumb.exists():
                thumb.unlink()
            return cursor.rowcount > 0

    def assign(self, hero: str, gear_ids: list[str], replace: bool) -> None:
        with self._lock:
            if replace and hero:
                self._db.execute("UPDATE gear SET assigned_to = '' WHERE assigned_to = ?", (hero,))
            for gear_id in gear_ids:
                self._db.execute("UPDATE gear SET assigned_to = ?, updated_at = ? WHERE id = ?", (hero, _now(), gear_id))
            self._db.commit()

    def _gear(self, row: sqlite3.Row) -> dict:
        lines = []
        for line in json.loads(row["lines_json"]):
            stat = line.get("stat") or self._stat_for_icon(line.get("icon_id") or "", line.get("unit") or "")
            if (line.get("kind") or "") == "sub" and stat in {"atk_flat", "atk_pct"}:
                stat = "all_atk_pct" if stat == "atk_pct" else "all_atk_flat"
            lines.append({**line, "stat": stat})
        return {
            "id": row["id"],
            "slot": row["slot"],
            "set_id": row["set_id"] or "",
            "attack_type": row["attack_type"] or "",
            "stars": row["stars"] or 0,
            "enhance": row["enhance"],
            "art_id": row["art_id"],
            "quantity": row["quantity"],
            "lines": lines,
            "assigned_to": row["assigned_to"] or "",
            "review": bool(row["review"]),
            "thumb": f"/media/thumbs/{row['id']}.png",
            "art": f"/media/arts/{row['art_id']}.png",
        }

    def relabel_icon(self, icon_id: str, stat_id: str, previous: str) -> bool:
        """Replace a wrong label, or fill an empty one, after a correction."""
        with self._lock:
            row = self._db.execute("SELECT stat_id FROM icons WHERE icon_id = ?", (icon_id,)).fetchone()
            if row is None:
                return False
            current = row["stat_id"] or ""
            allowed = {""}
            if previous:
                allowed.add(previous)
                if previous in SPLIT_STATS:
                    allowed.update(SPLIT_STATS[previous])
            if current not in allowed or current == stat_id:
                return False
            self._db.execute("UPDATE icons SET stat_id = ? WHERE icon_id = ?", (stat_id, icon_id))
            self._db.commit()
            return True

    def mark_base_attack(self, icon_id: str, attack_type: str) -> int:
        """The base icon above the main stat decides physical or magic."""
        if attack_type not in ("physical", "magic") or not icon_id:
            return 0
        changed = 0
        with self._lock:
            rows = self._db.execute("SELECT id, art_id, attack_type, lines_json FROM gear").fetchall()
            for row in rows:
                lines = json.loads(row["lines_json"])
                if not any((line.get("icon_id") or "") == icon_id and (line.get("kind") or "") == "base" for line in lines):
                    continue
                if (row["attack_type"] or "") == attack_type:
                    continue
                self._db.execute(
                    "UPDATE gear SET attack_type = ?, updated_at = ? WHERE id = ?",
                    (attack_type, _now(), row["id"]),
                )
                if row["art_id"]:
                    self._db.execute("UPDATE arts SET attack_type = ? WHERE art_id = ?", (attack_type, row["art_id"]))
                changed += 1
            if changed:
                self._db.commit()
        return changed

    def fill_icon_if_empty(self, icon_id: str, stat_id: str) -> bool:
        with self._lock:
            row = self._db.execute("SELECT stat_id FROM icons WHERE icon_id = ?", (icon_id,)).fetchone()
            if row is None or row["stat_id"]:
                return False
            self._db.execute("UPDATE icons SET stat_id = ? WHERE icon_id = ?", (stat_id, icon_id))
            self._db.commit()
            return True

    def _stat_for_icon(self, icon_id: str, unit: str) -> str:
        if not icon_id:
            return ""
        row = self._db.execute("SELECT stat_id FROM icons WHERE icon_id = ?", (icon_id,)).fetchone()
        stat = (row["stat_id"] if row else "") or ""
        if stat in SPLIT_STATS:
            percent, flat = SPLIT_STATS[stat]
            return percent if unit == "%" else flat
        return stat

    @staticmethod
    def _write_image(path: Path, image: np.ndarray) -> None:
        if path.exists() or image is None or image.size == 0:
            return
        cv2.imwrite(str(path), image)


def new_image_id(image: np.ndarray) -> str:
    return image_id(image)
