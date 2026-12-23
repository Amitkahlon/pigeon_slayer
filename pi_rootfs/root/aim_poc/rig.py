"""Camera + pan-tilt together (Pi only), for the aiming proof of concept."""
import os
import sys
import time

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "vision"))
sys.path.insert(0, os.path.join(ROOT, "pantilt"))

from camera import Camera, CameraError                       # noqa: E402
from pantilt_controller import PAN, TILT, PanTiltHat, load_config  # noqa: E402

SETTLE_MS = 700      # servo move + shake dying down, before a frame counts


def now_ms():
    return time.clock_gettime(time.CLOCK_MONOTONIC) * 1000


class Rig:
    def __init__(self, servos=True):
        """servos=False: a dry run, moves are only remembered, not sent."""
        self.config = load_config()
        self.cam = Camera(1280, 720)
        try:
            self.cam.start()
        except CameraError as e:
            sys.exit("error: %s" % e)
        self.hat = PanTiltHat() if servos else None
        self.pan = self.tilt = None
        self.moved_at = 0.0
        self.centre()

    @property
    def size(self):
        return self.cam.width, self.cam.height

    def move_to(self, pan, tilt):
        """One direct move (smooth on these servos); returns the angles used
        after clamping to the borders."""
        if self.hat is None:
            lo, hi = self.config[PAN]["min"], self.config[PAN]["max"]
            self.pan = min(max(pan, lo), hi)
            lo, hi = self.config[TILT]["min"], self.config[TILT]["max"]
            self.tilt = min(max(tilt, lo), hi)
        else:
            self.pan = self.hat.move(PAN, pan)
            self.tilt = self.hat.move(TILT, tilt)
        self.moved_at = now_ms()
        return self.pan, self.tilt

    def move_by(self, dpan, dtilt):
        return self.move_to(self.pan + dpan, self.tilt + dtilt)

    def centre(self):
        return self.move_to(self.config[PAN]["centre"],
                            self.config[TILT]["centre"])

    def fresh_frame(self):
        """The first frame taken at least SETTLE_MS after the last move."""
        while True:
            f = self.cam.latest(timeout=2.0)
            if f is None:
                sys.exit("error: no frame from the camera")
            if f.t_ms >= self.moved_at + SETTLE_MS:
                return f

    def close(self):
        self.cam.stop()
        if self.hat is not None:
            self.hat.close()


    def still_gray(self, n=8, with_raw=False):
        """A settled grey picture: n frames averaged (less noise in a dark
        room), smoothed, contrast stretched. For measuring, not for showing.
        with_raw: also return the plain average (true brightness 0..255)."""
        self.fresh_frame()
        acc = np.zeros((self.cam.height, self.cam.width), np.float32)
        for _ in range(n):
            f = self.cam.latest(timeout=2.0)
            acc += cv2.cvtColor(f.image, cv2.COLOR_BGR2GRAY)
        g = cv2.GaussianBlur(acc / n, (0, 0), 2)
        g = cv2.normalize(g, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        g = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(g)
        return (g, acc / n) if with_raw else g


def shift(a, b):
    """How far picture b is moved from picture a: (dx, dy, match 0..1)."""
    win = cv2.createHanningWindow(a.shape[::-1], cv2.CV_32F)
    (dx, dy), response = cv2.phaseCorrelate(np.float32(a), np.float32(b), win)
    return dx, dy, response
