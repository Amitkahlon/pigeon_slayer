"""Whole aiming loop with the real model and a simulated pan-tilt.

The 'camera' sees a 1280x720 window of a big scene; turning the servos
moves the window (by the calibrated focal lengths). A pigeon is pasted off
to one side. Detector + Aimer must bring it to the picture centre.
"""
import math
import os
import sys
import unittest

import cv2
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VISION = os.path.join(os.path.dirname(HERE), "vision")
sys.path.insert(0, HERE)
sys.path.insert(0, VISION)

from aim import AimCalibration                       # noqa: E402
from aimer import Aimer                              # noqa: E402
from bird_model import BirdModel                     # noqa: E402

CAL = AimCalibration(fx=890.0, fy=-764.0)            # measured on the Pi
W, H = 1280, 720


class SimPanTilt:
    def __init__(self, scene):
        self.scene = scene
        self.pan = self.tilt = 0.0                   # degrees from centre

    def frame(self):
        sh, sw = self.scene.shape[:2]
        # pan grows -> picture moves right (fx > 0) -> window moves left
        x0 = (sw - W) / 2 - CAL.fx * math.tan(math.radians(self.pan))
        y0 = (sh - H) / 2 - CAL.fy * math.tan(math.radians(self.tilt))
        x0, y0 = int(round(x0)), int(round(y0))
        return self.scene[y0:y0 + H, x0:x0 + W]


def scene_with_pigeon(px, py):
    rng = np.random.default_rng(0)
    scene = cv2.GaussianBlur(rng.integers(90, 160, (1800, 2600, 3),
                                          dtype=np.uint8), (0, 0), 3)
    bird = cv2.imread(os.path.join(VISION, "tests", "data", "pigeon.jpg"))
    bird = cv2.resize(bird, (480, 320), interpolation=cv2.INTER_AREA)
    bh, bw = bird.shape[:2]
    scene[py - bh // 2:py - bh // 2 + bh, px - bw // 2:px - bw // 2 + bw] = bird
    return scene


class SimAimingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = BirdModel(os.path.join(
            VISION, "models", "object_detection_nanodet_2022nov.onnx"))

    def run_loop(self, px, py, frames=30):
        rig = SimPanTilt(scene_with_pigeon(px, py))
        aimer = Aimer(CAL, W, H, conf=0.65, confirm=2, dead_band=30,
                      settle_ms=700)
        moves = 0
        for i in range(frames):
            t = i * 100.0                            # 10 fps
            dets = self.model.detect(rig.frame())
            move = aimer.update(t, dets, now_ms=t)
            if move:
                rig.pan += move[0]
                rig.tilt += move[1]
                moves += 1
        dets = self.model.detect(rig.frame())
        self.assertTrue(dets, "pigeon lost")
        return dets[0], moves

    def test_pigeon_up_left_gets_centred(self):
        bird, moves = self.run_loop(1300 - 330, 900 - 200)
        self.assertLessEqual(abs(bird.cx - W // 2), 40)
        self.assertLessEqual(abs(bird.cy - H // 2), 40)
        self.assertGreaterEqual(moves, 1)

    def test_pigeon_down_right_gets_centred(self):
        bird, moves = self.run_loop(1300 + 360, 900 + 180)
        self.assertLessEqual(abs(bird.cx - W // 2), 40)
        self.assertLessEqual(abs(bird.cy - H // 2), 40)

    def test_pigeon_at_centre_no_move(self):
        _, moves = self.run_loop(1300, 900, frames=10)
        self.assertEqual(moves, 0)


if __name__ == "__main__":
    unittest.main()
