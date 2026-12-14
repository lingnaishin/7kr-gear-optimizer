import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2

import numpy as np

from app.db import Store
from app.debug_read import stage_pending
from app.detect import find_cards
from app.read_card import read_card
from app.record import record_screenshot, save_confirmed
from app.sets import SET_DIR, identify_set

SHOT = Path(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg")
ARMOR = Path(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")


class ScanTests(unittest.TestCase):
    def test_weapon_card_reads_the_visible_numbers(self):
        if not SHOT.exists():
            self.skipTest("sample screenshot is not on this machine")
        image = cv2.imread(str(SHOT))
        cards = find_cards(image)
        self.assertGreaterEqual(len(cards), 15)
        self.assertLessEqual(len(cards), 16)
        parsed = read_card(cards[0]["image"])
        self.assertEqual(parsed["stars"], 6)
        values = {(line["value"], line["unit"]) for line in parsed["lines"]}
        self.assertIn((304, ""), values)
        self.assertIn((100, ""), values)
        self.assertIsInstance(parsed["set_id"], str)

    def test_set_templates_cover_the_nine_sets(self):
        names = {path.stem for path in SET_DIR.glob("*.png")}
        self.assertEqual(
            names,
            {
                "vanguard",
                "bounty_tracker",
                "paladin",
                "gatekeeper",
                "guardian",
                "assassin",
                "avenger",
                "spellweaver",
                "orchestrator",
            },
        )
        self.assertEqual(identify_set(np.zeros((40, 80, 3), np.uint8)), "")

    def test_sixteenth_card_keeps_its_own_frame(self):
        path = Path(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-b5d0e11a-8b2a-4308-aa80-0664b753b47d.jpg")
        if not path.exists():
            self.skipTest("sample screenshot is not on this machine")
        cards = find_cards(cv2.imread(str(path)))
        self.assertEqual(len(cards), 16)
        # The card above has a broken bottom edge. That used to swallow this
        # card's top, so the 16th box slid down onto the next row.
        bottoms = [card["rect"][1] + card["rect"][3] for card in cards[-4:]]
        self.assertLessEqual(max(bottoms) - min(bottoms), 4)
        self.assertEqual(read_card(cards[15]["image"])["stars"], 6)

    def test_armor_grid_finds_a_full_page(self):
        if not ARMOR.exists():
            self.skipTest("sample screenshot is not on this machine")
        cards = find_cards(cv2.imread(str(ARMOR)))
        self.assertLessEqual(len(cards), 16)
        starred = [card for card in cards if read_card(card["image"])["stars"] >= 1]
        self.assertGreaterEqual(len(starred), 12)

    def test_highlighted_tab_picks_the_equipment(self):
        from app.detect import inventory_tab

        weapon = Path(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg")
        armor = Path(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
        crop = Path(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-413d1e6a-a5d3-44f4-9436-277f3f1ac32f.png")
        if not weapon.exists() or not armor.exists() or not crop.exists():
            self.skipTest("sample screenshots are not on this machine")
        self.assertEqual(inventory_tab(cv2.imread(str(weapon))), "weapon")
        self.assertEqual(inventory_tab(cv2.imread(str(armor))), "armor")
        self.assertEqual(inventory_tab(cv2.imread(str(crop))), "armor")

    def test_skipped_card_is_not_saved(self):
        images = []
        for mark in (4, 24, 48):
            image = np.zeros((30, 80, 3), np.uint8)
            image[:, mark : mark + 3] = 255
            images.append(image)
        cards = [{"image": image, "rect": (0, 0, 80, 30)} for image in images]
        parsed = {"stars": 2, "enhance": 1, "lines": [], "attack_type": "", "set_id": ""}

        class Store:
            def __init__(self):
                self.seen = []

            def ingest(self, slot, parsed, card, quantity=1):
                self.seen.append(int(np.argmax(card[0, :, 0] > 0)))
                return {"status": "added", "id": "x"}

        store = Store()
        with (
            patch("app.record.find_cards", return_value=cards),
            patch("app.record.inventory_tab", return_value="weapon"),
            patch("app.record.read_card", return_value=parsed),
        ):
            result = record_screenshot(store, images[0], "weapon", {1})
        self.assertEqual(store.seen, [4, 48])
        self.assertEqual(result["added"], 2)
        self.assertEqual(result["cards"], 2)


class ConfirmAddTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "inventory.db")

    def tearDown(self):
        self.store._db.close()
        self.tmp.cleanup()
        stage_pending([])

    def test_add_saves_the_confirmed_stat_without_reading_again(self):
        icon = np.zeros((8, 8, 3), np.uint8)
        stage_pending(
            [
                {
                    "index": 0,
                    "image": np.full((40, 90, 3), 3, np.uint8),
                    "art_id": "art-confirm",
                    "artwork": icon,
                    "set_id": "",
                    "attack_type": "",
                    "stars": 6,
                    "enhance": 12,
                    "review": True,
                    "lines": [
                        {
                            "kind": "main",
                            "place": "main",
                            "value": 28,
                            "unit": "%",
                            "text": "28%",
                            "stat": "",
                            "token": "main-icon",
                            "icon": icon,
                            "icon_id": "icon-main",
                        }
                    ],
                }
            ]
        )
        with patch("app.record.read_card", side_effect=AssertionError("the screenshot was read again")):
            result = save_confirmed(
                self.store,
                "weapon",
                [
                    {
                        "index": 0,
                        "set_id": "vanguard",
                        "attack_type": "physical",
                        "stars": 6,
                        "enhance": 12,
                        "lines": [
                            {
                                "token": "main-icon",
                                "place": "main",
                                "kind": "main",
                                "stat": "crit_rate",
                                "value": 28,
                                "unit": "%",
                                "text": "28%",
                            }
                        ],
                    }
                ],
            )
        self.assertEqual(result["added"], 1)
        saved = self.store.list_gear()[0]
        self.assertEqual(saved["set_id"], "vanguard")
        self.assertEqual(saved["lines"][0]["stat"], "crit_rate")
        self.assertEqual(saved["lines"][0]["value"], 28)
        self.assertEqual(saved["lines"][0]["unit"], "%")


if __name__ == "__main__":
    unittest.main()
