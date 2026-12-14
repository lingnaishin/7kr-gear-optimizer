import unittest
from pathlib import Path

import cv2
import numpy as np

from app.catalog import attack_kind
from app.icon_match import match_stat

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "app" / "stats" / "physical_attack.png"


class IconMatchTests(unittest.TestCase):
    def test_physical_attack_template_matches_itself(self):
        image = cv2.imread(str(TEMPLATE), cv2.IMREAD_GRAYSCALE)
        self.assertEqual(match_stat(image), "atk")

    def test_a_solid_block_is_not_physical_attack(self):
        block = np.full((12, 12, 3), 255, np.uint8)
        self.assertEqual(match_stat(block), "")

    def test_magic_attack_can_be_learned_as_the_base_stat(self):
        import tempfile

        from app import icon_match

        image = np.zeros((28, 28), np.uint8)
        image[4:24, 8:12] = 255
        image[8:12, 4:24] = 255
        image[16:20, 4:24] = 255
        color = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        previous = icon_match.LEARNED
        with tempfile.TemporaryDirectory() as folder:
            icon_match.LEARNED = Path(folder)
            icon_match.forget_templates()
            try:
                icon_match.learn_icon(color, "matk")
                self.assertEqual(match_stat(color), "matk")
                self.assertEqual(attack_kind("matk"), "magic")
                self.assertEqual(attack_kind("atk"), "physical")
                self.assertEqual(attack_kind("atk_flat"), "physical")
                self.assertEqual(attack_kind(""), "")
            finally:
                icon_match.LEARNED = previous
                icon_match.forget_templates()

    def test_a_saved_outline_is_recognized_next_time(self):
        import tempfile
        from pathlib import Path

        from app import icon_match

        image = np.zeros((28, 28), np.uint8)
        image[6:22, 12:16] = 255
        image[12:16, 6:22] = 255
        color = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        previous = icon_match.LEARNED
        with tempfile.TemporaryDirectory() as folder:
            icon_match.LEARNED = Path(folder)
            icon_match.forget_templates()
            try:
                icon_match.learn_icon(color, "speed")
                self.assertEqual(match_stat(color), "speed")
            finally:
                icon_match.LEARNED = previous
                icon_match.forget_templates()


if __name__ == "__main__":
    unittest.main()
