"""Tests for bird_model.py (run from pi_rootfs/root/vision:
python3 -m unittest discover -s tests -v)."""
import os
import sys
import unittest

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
VISION = os.path.dirname(HERE)
sys.path.insert(0, VISION)

from bird_model import BirdModel, Detection  # noqa: E402

MODEL = os.path.join(VISION, "models", "object_detection_nanodet_2022nov.onnx")
DATA = os.path.join(HERE, "data")


def load(name):
    img = cv2.imread(os.path.join(DATA, name))
    assert img is not None, name
    return img


class BirdModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = BirdModel(MODEL, kind="nanodet", conf=0.5)
        cls.pigeon = load("pigeon.jpg")

    def test_input_size(self):
        self.assertEqual(self.model.input_size, (416, 416))

    def test_finds_pigeon(self):
        dets = self.model.detect(self.pigeon)
        self.assertGreaterEqual(len(dets), 1)
        self.assertIsInstance(dets[0], Detection)
        self.assertGreater(dets[0].conf, 0.65)

    def test_box_is_on_the_pigeon(self):
        # pigeon.jpg: the bird stands in the lower middle of the photo
        h, w = self.pigeon.shape[:2]
        d = self.model.detect(self.pigeon)[0]
        self.assertTrue(w * 0.1 < d.cx < w * 0.9, d)
        self.assertTrue(h * 0.4 < d.cy < h, d)
        self.assertTrue(w * 0.2 < d.w < w * 0.9, d)

    def test_finds_smaller_pigeon(self):
        dets = self.model.detect(load("pigeon_small.jpg"))
        self.assertGreaterEqual(len(dets), 1)
        self.assertGreater(dets[0].conf, 0.5)

    def test_ignores_people(self):
        self.assertEqual(self.model.detect(load("people.jpg")), [])

    def test_sorted_by_conf(self):
        # two pigeons side by side give two detections
        two = np.hstack([self.pigeon, self.pigeon])
        dets = self.model.detect(two)
        self.assertGreaterEqual(len(dets), 2)
        confs = [d.conf for d in dets]
        self.assertEqual(confs, sorted(confs, reverse=True))

    def test_portrait_photo(self):
        # a tall picture (upright pigeon with sky above it): the model's
        # square input gets padding left and right instead of top and bottom
        h, w = self.pigeon.shape[:2]
        portrait = np.full((w * 2, w, 3), 200, np.uint8)
        portrait[-h:] = self.pigeon
        dets = self.model.detect(portrait)
        self.assertGreaterEqual(len(dets), 1)
        self.assertGreater(dets[0].conf, 0.65)
        h, w = portrait.shape[:2]
        for d in dets:
            self.assertTrue(0 <= d.cx <= w and 0 <= d.cy <= h, d)

    def test_boxes_inside_frame(self):
        # the pigeon pasted at the right edge of a grey 1280x720 canvas,
        # its right part cut off
        canvas = np.full((720, 1280, 3), 128, np.uint8)
        bird = cv2.resize(self.pigeon, (640, 427))
        canvas[293:720, 900:1280] = bird[:, :380]
        dets = self.model.detect(canvas)
        self.assertGreaterEqual(len(dets), 1)
        for d in dets:
            self.assertGreaterEqual(d.cx - d.w // 2, 0, d)
            self.assertLessEqual(d.cx + (d.w + 1) // 2, 1280, d)
            self.assertGreaterEqual(d.cy - d.h // 2, 0, d)
            self.assertLessEqual(d.cy + (d.h + 1) // 2, 720, d)

    def test_only_above_threshold(self):
        strict = BirdModel(MODEL, kind="nanodet", conf=0.99)
        self.assertEqual(strict.detect(self.pigeon), [])

    def test_unknown_kind(self):
        with self.assertRaises(ValueError):
            BirdModel(MODEL, kind="ssd")


if __name__ == "__main__":
    unittest.main()
