"""Tests for camera.LatestSlot: hands over only the newest frame."""
import os
import sys
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from camera import LatestSlot  # noqa: E402


class LatestSlotTest(unittest.TestCase):
    def test_newest_wins(self):
        slot = LatestSlot()
        for item in (1, 2, 3):
            slot.put(item)
        self.assertEqual(slot.get(timeout=0.1), 3)

    def test_get_waits_for_new(self):
        slot = LatestSlot()
        slot.put(3)
        self.assertEqual(slot.get(timeout=0.1), 3)
        self.assertIsNone(slot.get(timeout=0.05))     # nothing newer yet
        threading.Timer(0.05, slot.put, args=(4,)).start()
        t = time.time()
        self.assertEqual(slot.get(timeout=2), 4)
        self.assertLess(time.time() - t, 1.0)

    def test_empty_times_out(self):
        slot = LatestSlot()
        t = time.time()
        self.assertIsNone(slot.get(timeout=0.05))
        self.assertLess(time.time() - t, 0.5)


if __name__ == "__main__":
    unittest.main()
