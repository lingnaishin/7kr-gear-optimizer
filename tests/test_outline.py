import unittest
from pathlib import Path

import cv2
import numpy as np

from app.outline import ICON_PX, _OFFSETS, nudge_slot, reset_slot_offsets, slot_crop, slot_names, slot_rect, trim_to_outline
from app.read_card import _read_outlined, read_card

ARMOR = Path(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-2bac8181-cac9-44b4-af13-a6b7930396c8.png")

CARD = Path(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-2d67dec7-7320-4162-a05b-22a59b8e1ab6.png")


class OutlineTests(unittest.TestCase):
    def test_vanguard_card_is_read_from_its_frame(self):
        if not CARD.exists():
            self.skipTest("sample card is not on this machine")
        parsed = read_card(cv2.imread(str(CARD)))
        self.assertTrue(parsed["outlined"])
        self.assertEqual(parsed["set_id"], "vanguard")
        self.assertEqual(parsed["attack_type"], "physical")
        self.assertEqual(parsed["enhance"], 15)
        self.assertEqual(parsed["stars"], 6)
        got = [(line["kind"], line["value"], line["unit"], line["stat"]) for line in parsed["lines"]]
        self.assertEqual(
            got,
            [
                ("base", 304.0, "", "atk"),
                ("main", 28.0, "%", "atk"),
                ("sub", 15.0, "%", "effect_res"),
                ("sub", 5.0, "%", "def"),
                ("sub", 15.0, "%", "all_atk"),
                ("sub", 100.0, "", "all_atk"),
            ],
        )

    def test_weapon_layout_ignores_the_armor_row(self):
        if not CARD.exists():
            self.skipTest("sample card is not on this machine")
        image = cv2.imread(str(CARD))
        weapon = read_card(image)
        forced = read_card(image, "armor")
        self.assertEqual(
            [(line["kind"], line["value"], line["unit"], line["stat"]) for line in weapon["lines"]],
            [(line["kind"], line["value"], line["unit"], line["stat"]) for line in forced["lines"]],
        )
        self.assertEqual(forced["attack_type"], "physical")
        self.assertNotIn("base_r", [line.get("place") for line in forced["lines"]])
        self.assertNotIn("base_l_num", slot_names())
        self.assertNotIn("base_r_icon", slot_names("weapon"))

    def test_armor_reads_defense_and_hp_before_the_main_stat(self):
        if not ARMOR.exists():
            self.skipTest("sample card is not on this machine")
        parsed = _read_outlined(cv2.imread(str(ARMOR)), "armor")
        bases = [(line["place"], line["value"], line["unit"]) for line in parsed["lines"] if line["kind"] == "base"]
        self.assertEqual(bases, [("base", 189.0, ""), ("base_r", 1079.0, "")])
        self.assertEqual(parsed["attack_type"], "")
        self.assertLess(
            parsed["lines"].index(next(line for line in parsed["lines"] if line["place"] == "base_r")),
            parsed["lines"].index(next(line for line in parsed["lines"] if line["kind"] == "main")),
        )

    def test_stat_icons_share_one_square_on_the_frame(self):
        if not CARD.exists():
            self.skipTest("sample card is not on this machine")
        card, _box = trim_to_outline(cv2.imread(str(CARD)))
        self.assertIsNotNone(card)
        names = ["base_icon", "main_icon", "l1_icon", "r1_icon", "l2_icon", "r2_icon"]
        rects = [slot_rect(card, name) for name in names]
        side = rects[0][2]
        self.assertGreater(side, 8)
        for _x, _y, width, height in rects:
            self.assertEqual((width, height), (side, side))
        # Left column shares x. Right column shares x. Each row shares y.
        self.assertEqual(rects[0][0], rects[1][0])
        self.assertEqual(rects[0][0], rects[2][0])
        self.assertEqual(rects[0][0], rects[4][0])
        self.assertEqual(rects[3][0], rects[5][0])
        self.assertEqual(rects[2][1], rects[3][1])
        self.assertEqual(rects[4][1], rects[5][1])
        for name in names:
            self.assertEqual(slot_crop(card, name).shape[:2], (ICON_PX, ICON_PX))

    def test_nudge_moves_only_the_named_box(self):
        original = _OFFSETS.read_text(encoding="utf-8") if _OFFSETS.is_file() else None
        try:
            reset_slot_offsets()
            card = np.zeros((60, 180, 3), np.uint8)
            before = slot_rect(card, "base_num")
            other = slot_rect(card, "main_num")
            nudge_slot("base_num", "x", 0.05)
            moved = slot_rect(card, "base_num")
            self.assertEqual(moved[0], before[0] + round(0.05 * card.shape[1]))
            self.assertEqual(moved[1], before[1])
            self.assertEqual(slot_rect(card, "main_num"), other)
            nudge_slot("base_num", "y", -0.05)
            lowered = slot_rect(card, "base_num")
            self.assertEqual(lowered[1], before[1] + round(-0.05 * card.shape[0]))
        finally:
            if original is None:
                _OFFSETS.unlink(missing_ok=True)
            else:
                _OFFSETS.write_text(original, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
