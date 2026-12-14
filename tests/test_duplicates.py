import tempfile
import unittest
from pathlib import Path

import numpy as np

from app.db import Store
from app.duplicates import same_equipment
from app.optimizer import optimize


def line(kind, stat, value, unit="%", place=""):
    return {"kind": kind, "place": place, "stat": stat, "value": value, "unit": unit, "icon_id": stat or place}


def piece(pid, slot="weapon", set_id="assassin", main=24, subs=(12, 8, 6, 4), base=300):
    return {
        "id": pid,
        "slot": slot,
        "set_id": set_id,
        "attack_type": "",
        "thumb": "",
        "lines": [
            line("base", "atk_flat", base, "", "base"),
            line("main", "crit_rate", main, "%", "main"),
            line("sub", "crit_damage", subs[0], "%", "l1"),
            line("sub", "speed", subs[1], "", "r1"),
            line("sub", "atk_pct", subs[2], "%", "l2"),
            line("sub", "hp_pct", subs[3], "%", "r2"),
        ],
    }


class SameEquipmentTests(unittest.TestCase):
    def test_same_set_type_main_and_four_subs_are_one_piece(self):
        left = piece("a", base=100)
        right = piece("b", base=900)
        self.assertTrue(same_equipment(left, right))

    def test_a_different_set_is_not_the_same_piece(self):
        self.assertFalse(same_equipment(piece("a", set_id="assassin"), piece("b", set_id="guardian")))

    def test_a_different_equipment_type_is_not_the_same_piece(self):
        self.assertFalse(same_equipment(piece("a", slot="weapon"), piece("b", slot="armor")))

    def test_a_different_main_stat_is_not_the_same_piece(self):
        other = piece("b")
        other["lines"][1] = line("main", "atk_pct", 24, "%", "main")
        self.assertFalse(same_equipment(piece("a"), other))

    def test_each_substat_line_is_checked(self):
        for index in range(4):
            subs = [12, 8, 6, 4]
            subs[index] = 99
            self.assertFalse(same_equipment(piece("a"), piece("b", subs=tuple(subs))), index)

    def test_swapped_substat_lines_are_not_the_same_piece(self):
        other = piece("b")
        other["lines"][2] = line("sub", "speed", 8, "", "l1")
        other["lines"][3] = line("sub", "crit_damage", 12, "%", "r1")
        self.assertFalse(same_equipment(piece("a"), other))

    def test_a_missing_substat_line_does_not_match_a_filled_one(self):
        other = piece("b")
        other["lines"] = [row for row in other["lines"] if row["place"] != "r2"]
        self.assertFalse(same_equipment(piece("a"), other))


class DuplicateEquipTests(unittest.TestCase):
    def test_the_same_piece_is_not_equipped_twice(self):
        pieces = [
            piece("copy-a", main=30),
            piece("copy-b", main=30, base=10),
            piece("other", main=20, subs=(11, 8, 6, 4)),
        ]
        result = optimize(
            pieces,
            [{"stat": "crit_rate", "minimum": 0, "mode": "maximize"}],
            weapon_slots=2,
            armor_slots=0,
        )
        chosen = {item["id"] for item in result["loadouts"][0]["pieces"]}
        self.assertEqual(chosen, {"copy-a", "other"})
        self.assertEqual(result["loadouts"][0]["targets"][0]["value"], 65)

    def test_one_different_substat_line_can_be_equipped_with_the_other(self):
        pieces = [
            piece("left", subs=(12, 8, 6, 4)),
            piece("right", subs=(12, 8, 6, 9)),
        ]
        result = optimize(
            pieces,
            [{"stat": "crit_rate", "minimum": 0, "mode": "maximize"}],
            weapon_slots=2,
            armor_slots=0,
        )
        chosen = {item["id"] for item in result["loadouts"][0]["pieces"]}
        self.assertEqual(chosen, {"left", "right"})


class IngestDuplicateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "inventory.db")

    def tearDown(self):
        self.store._db.close()
        self.tmp.cleanup()

    def test_a_card_with_the_same_seven_fields_is_not_added_again(self):
        first = self.store.ingest("weapon", _parsed(), _card(1))
        second = self.store.ingest("weapon", _parsed(), _card(2))
        self.assertEqual(first["status"], "added")
        self.assertEqual(second["status"], "duplicate")
        self.assertEqual(len(self.store.list_gear()), 1)

    def test_a_different_substat_line_is_added(self):
        self.store.ingest("weapon", _parsed(), _card(1))
        changed = _parsed()
        changed["lines"][5] = {**changed["lines"][5], "value": 15, "text": "15%"}
        result = self.store.ingest("weapon", changed, _card(2))
        self.assertEqual(result["status"], "added")
        self.assertEqual(len(self.store.list_gear()), 2)


def _card(level: int) -> np.ndarray:
    return np.full((40, 40, 3), level, np.uint8)


def _parsed():
    art = np.zeros((8, 8, 3), np.uint8)
    return {
        "art_id": "art-test",
        "artwork": art,
        "set_id": "assassin",
        "attack_type": "physical",
        "stars": 5,
        "enhance": 12,
        "review": False,
        "lines": [
            {**line("base", "atk_flat", 300, "", "base"), "icon": art, "text": "300"},
            {**line("main", "crit_rate", 24, "%", "main"), "icon": art, "text": "24%"},
            {**line("sub", "crit_damage", 12, "%", "l1"), "icon": art, "text": "12%"},
            {**line("sub", "speed", 8, "", "r1"), "icon": art, "text": "8"},
            {**line("sub", "atk_pct", 6, "%", "l2"), "icon": art, "text": "6%"},
            {**line("sub", "hp_pct", 4, "%", "r2"), "icon": art, "text": "4%"},
        ],
    }


if __name__ == "__main__":
    unittest.main()
