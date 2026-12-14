import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from app import digits
from app import icon_match


class RelearnTests(unittest.TestCase):
    def test_a_reported_stat_replaces_the_learned_outline(self):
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
                self.assertEqual(icon_match.match_stat(color), "speed")
                icon_match.relearn_icon(color, "crit_rate")
                self.assertEqual(icon_match.match_stat(color), "crit_rate")
                self.assertEqual(list(Path(folder, "speed").glob("*.png")), [])
            finally:
                icon_match.LEARNED = previous
                icon_match.forget_templates()

    def test_a_reported_number_replaces_the_learned_digit(self):
        image = np.zeros((24, 16), np.uint8)
        image[4:20, 4:8] = 255
        image[4:8, 4:12] = 255
        color = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        previous = digits.LEARNED
        with tempfile.TemporaryDirectory() as folder:
            digits.LEARNED = Path(folder)
            digits.forget_templates()
            try:
                digits.learn_number(color, "4")
                self.assertIn("4", digits.read_bright(color)[0])
                digits.relearn_number(color, "7")
                self.assertEqual(digits.read_bright(color)[0], "7")
                self.assertFalse(any(path.name.startswith("4_") for path in Path(folder).glob("*.png")))
            finally:
                digits.LEARNED = previous
                digits.forget_templates()


if __name__ == "__main__":
    unittest.main()
