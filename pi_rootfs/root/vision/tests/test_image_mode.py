"""Tests for bird_view.annotate and bird_detector.py --image."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
VISION = os.path.dirname(HERE)
sys.path.insert(0, VISION)

from bird_model import BirdModel, Detection  # noqa: E402
from bird_view import annotate  # noqa: E402

MODEL = os.path.join(VISION, "models", "object_detection_nanodet_2022nov.onnx")
DATA = os.path.join(HERE, "data")
DETECTOR = os.path.join(VISION, "bird_detector.py")


class AnnotateTest(unittest.TestCase):
    def test_annotate_copies(self):
        img = np.full((360, 640, 3), 90, np.uint8)
        before = img.copy()
        out = annotate(img, [Detection(320, 180, 100, 80, 0.83)])
        self.assertEqual(out.shape, img.shape)
        self.assertFalse(np.array_equal(out, img))
        self.assertTrue(np.array_equal(img, before))

    def test_annotate_stats(self):
        img = np.full((360, 640, 3), 90, np.uint8)
        plain = annotate(img, [])
        with_stats = annotate(img, [], {"fps": 6.1, "model_ms": 142,
                                        "latency_ms": 231})
        self.assertFalse(np.array_equal(plain, with_stats))


class ImageModeTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def copy(self, name):
        dst = os.path.join(self.dir, name)
        shutil.copy(os.path.join(DATA, name), dst)
        return dst

    def test_run_image_pigeon(self):
        from bird_detector import run_image
        path = self.copy("pigeon.jpg")
        dets = run_image(path, BirdModel(MODEL))
        self.assertGreaterEqual(len(dets), 1)
        out = os.path.join(self.dir, "pigeon_detected.jpg")
        self.assertTrue(os.path.exists(out))
        self.assertIsNotNone(cv2.imread(out))

    def run_cli(self, *args):
        return subprocess.run([sys.executable, DETECTOR] + list(args),
                              capture_output=True, text=True, timeout=120)

    def test_cli_pigeon(self):
        res = self.run_cli("--image", self.copy("pigeon.jpg"))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertRegex(res.stdout,
                         r"bird cx=\d+ cy=\d+ w=\d+ h=\d+ conf=0\.\d\d")

    def test_cli_people(self):
        res = self.run_cli("--image", self.copy("people.jpg"))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("no birds", res.stdout)

    def test_cli_conf_option(self):
        res = self.run_cli("--image", self.copy("pigeon.jpg"),
                           "--conf", "0.99")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("no birds", res.stdout)

    def test_cli_missing_file(self):
        res = self.run_cli("--image", "/nonexistent.jpg")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("cannot read", res.stderr)
        self.assertNotIn("Traceback", res.stderr)

    def test_cli_missing_model(self):
        res = self.run_cli("--image", self.copy("pigeon.jpg"),
                           "--model", "/nonexistent.onnx")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("cannot load model", res.stderr)
        self.assertNotIn("Traceback", res.stderr)


if __name__ == "__main__":
    unittest.main()
