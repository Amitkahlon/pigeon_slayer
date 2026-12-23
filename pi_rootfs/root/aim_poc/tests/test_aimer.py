"""Tests for aimer.Aimer: when to aim at a bird, and how far."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "vision"))

from aim import AimCalibration                      # noqa: E402
from aimer import Aimer                             # noqa: E402
from bird_model import Detection                    # noqa: E402

CAL = AimCalibration(fx=900.0, fy=-760.0)
RIGHT = Detection(cx=900, cy=360, w=80, h=60, conf=0.80)   # 260 px right


def aimer():
    return Aimer(CAL, 1280, 720, conf=0.65, confirm=2, dead_band=30,
                 settle_ms=700, max_jump_px=150)


class AimerTest(unittest.TestCase):
    def test_no_bird_no_move(self):
        a = aimer()
        self.assertIsNone(a.update(0, [], now_ms=0))
        self.assertIsNone(a.update(100, [], now_ms=100))

    def test_one_frame_is_not_enough(self):
        self.assertIsNone(aimer().update(0, [RIGHT], now_ms=0))

    def test_two_frames_aim(self):
        a = aimer()
        a.update(0, [RIGHT], now_ms=10)
        move = a.update(100, [RIGHT], now_ms=110)
        self.assertIsNotNone(move)
        dpan, dtilt = move
        self.assertLess(dpan, 0)       # fx > 0: a bird on the right -> pan down
        self.assertEqual(dtilt, 0.0)   # already level with the centre

    def test_low_confidence_never_aims(self):
        a = aimer()
        weak = RIGHT._replace(conf=0.60)
        for t in range(0, 1000, 100):
            self.assertIsNone(a.update(t, [weak], now_ms=t))

    def test_frames_before_settled_are_ignored(self):
        a = aimer()
        a.update(0, [RIGHT], now_ms=0)
        self.assertIsNotNone(a.update(100, [RIGHT], now_ms=100))  # moved at 100
        # taken before 100 + 700 ms: the picture may still be moving
        self.assertIsNone(a.update(500, [RIGHT], now_ms=520))
        self.assertIsNone(a.update(790, [RIGHT], now_ms=800))
        # settled again: needs two new frames
        self.assertIsNone(a.update(800, [RIGHT], now_ms=820))
        self.assertIsNotNone(a.update(900, [RIGHT], now_ms=920))

    def test_centred_bird_no_move(self):
        a = aimer()
        mid = RIGHT._replace(cx=650, cy=350)
        a.update(0, [mid], now_ms=0)
        self.assertIsNone(a.update(100, [mid], now_ms=100))

    def test_bird_jumping_far_restarts_confirmation(self):
        a = aimer()
        a.update(0, [RIGHT], now_ms=0)
        far = RIGHT._replace(cx=200)
        self.assertIsNone(a.update(100, [far], now_ms=100))
        self.assertIsNotNone(a.update(200, [far], now_ms=200))

    def test_best_bird_is_used(self):
        a = aimer()
        left = Detection(cx=300, cy=360, w=80, h=60, conf=0.90)
        a.update(0, [left, RIGHT], now_ms=0)
        dpan, _ = a.update(100, [left, RIGHT], now_ms=100)
        self.assertGreater(dpan, 0)    # aims at the left (stronger) bird


if __name__ == "__main__":
    unittest.main()
