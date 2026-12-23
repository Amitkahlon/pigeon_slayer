#!/usr/bin/env python3
"""Check the camera capture (Pi only): 30 frames, their size, rate and age.

Passes when: shape is (720, 1280, 3), seq and t_ms increase, and every
frame is 0..200 ms old when we get it (proves t_ms is CLOCK_MONOTONIC).
Saves one frame as /tmp/check.jpg: look at it (upright, colours right).
"""
import sys
import time

import cv2

from camera import Camera, CameraError


def main():
    cam = Camera(1280, 720)
    try:
        cam.start()
    except CameraError as e:
        sys.exit("error: %s" % e)
    frames, ages = [], []
    try:
        while len(frames) < 30:
            f = cam.latest(timeout=2.0)
            if f is None:
                sys.exit("error: no frame for 2 s")
            ages.append(time.clock_gettime(time.CLOCK_MONOTONIC) * 1000
                        - f.t_ms)
            frames.append(f)
    finally:
        cam.stop()
    cv2.imwrite("/tmp/check.jpg", frames[-1].image)
    seqs = [f.seq for f in frames]
    times = [f.t_ms for f in frames]
    fps = (len(times) - 1) * 1000 / (times[-1] - times[0])
    print("shape", frames[0].image.shape)
    print("fps %.1f" % fps)
    print("age ms: min %.0f max %.0f" % (min(ages), max(ages)))
    ok = (frames[0].image.shape == (720, 1280, 3)
          and all(b > a for a, b in zip(seqs, seqs[1:]))
          and all(b > a for a, b in zip(times, times[1:]))
          and all(0 <= a <= 200 for a in ages))
    print("PASS" if ok else "FAIL", "- saved /tmp/check.jpg")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
