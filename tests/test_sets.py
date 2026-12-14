import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from app import sets


def _magenta_badge() -> np.ndarray:
    color = cv2.cvtColor(np.uint8([[[150, 220, 220]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()
    image = np.zeros((32, 32, 3), np.uint8)
    cv2.circle(image, (16, 16), 9, color, 2)
    cv2.line(image, (16, 8), (16, 24), color, 2)
    return image


class SetBadgeTests(unittest.TestCase):
    def test_a_second_copy_of_the_same_badge_still_names_the_set(self):
        crop = _magenta_badge()
        previous = sets.LEARNED
        with tempfile.TemporaryDirectory() as folder:
            sets.LEARNED = Path(folder)
            sets.forget_templates()
            try:
                sets.learn_set(crop, "guardian")
                sets.learn_set(crop, "guardian")
                self.assertEqual(sets.identify_badge(crop), "guardian")
            finally:
                sets.LEARNED = previous
                sets.forget_templates()

    def test_a_blank_crop_stays_unlabeled(self):
        blank = np.zeros((24, 24, 3), np.uint8)
        self.assertEqual(sets.identify_badge(blank), "")


if __name__ == "__main__":
    unittest.main()
