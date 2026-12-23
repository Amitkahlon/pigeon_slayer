"""Tests for aim.py: picture offset -> servo move."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aim import AimCalibration, correction, fit_focal  # noqa: E402

# focal lengths in pixels; the sign says which way the picture moves
CAL = AimCalibration(fx=1000.0, fy=-1000.0)


class AimTest(unittest.TestCase):
    def test_centre_needs_no_move(self):
        self.assertEqual(correction(CAL, 640, 360, 1280, 720, dead_band=20),
                         (0.0, 0.0))

    def test_inside_dead_band_needs_no_move(self):
        self.assertEqual(correction(CAL, 655, 350, 1280, 720, dead_band=20),
                         (0.0, 0.0))

    def test_right_of_centre(self):
        # 1000 px focal length, 100 px right: atan(0.1) = 5.71 deg
        dpan, dtilt = correction(CAL, 740, 360, 1280, 720, dead_band=20)
        self.assertAlmostEqual(dpan, -math.degrees(math.atan(0.1)), places=3)
        self.assertEqual(dtilt, 0.0)

    def test_below_centre_uses_its_own_sign(self):
        dpan, dtilt = correction(CAL, 640, 460, 1280, 720, dead_band=20)
        self.assertEqual(dpan, 0.0)
        self.assertAlmostEqual(dtilt, math.degrees(math.atan(0.1)), places=3)

    def test_fit_focal_roundtrip(self):
        # turning 5 deg moved the picture by f * tan(5 deg) pixels
        f = fit_focal(5.0, 1000 * math.tan(math.radians(5)))
        self.assertAlmostEqual(f, 1000.0, places=6)
        self.assertAlmostEqual(fit_focal(-5.0, 1000 * math.tan(math.radians(5))),
                               -1000.0, places=6)

    def test_fit_focal_rejects_no_shift(self):
        with self.assertRaises(ValueError):
            fit_focal(5.0, 0.5)


if __name__ == "__main__":
    unittest.main()
