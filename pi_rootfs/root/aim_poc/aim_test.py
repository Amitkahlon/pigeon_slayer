#!/usr/bin/env python3
"""Prove the aiming works without a bird (Pi only).

For each target: from the centre position, take a detailed spot of the
picture off-centre (a stand-in for a bird), make ONE aiming move to it
(exactly what a bird would trigger), then find the spot again and measure
how far it is from the picture centre. Then it keeps correcting from the
new picture (as tracking a bird does) until the spot is within DEAD_BAND
of the centre, at most MAX_MOVES moves. Saves /tmp/aim_test.jpg.
"""
import sys

import cv2
import numpy as np

from aim import correction, load_calibration
from rig import Rig

PATCH = 120                  # spot size, pixels
TARGETS = [(+250, -130), (-250, -130), (-250, +130), (+250, +130),
           (+420, 0), (0, -220)]                # offsets from the centre
PASS_PX = 40                 # spot within this of the centre = hit
DEAD_BAND = 25               # close enough: no more moves
MAX_MOVES = 4
MIN_SCORE = 0.5              # a weaker match = spot lost
MIN_BRIGHTNESS = 3.0         # darker spot (0..255) = nothing to see there


def find(img, patch):
    """Centre of the best match of patch in img, and the match score."""
    r = cv2.matchTemplate(img, patch, cv2.TM_CCOEFF_NORMED)
    _, score, _, (x, y) = cv2.minMaxLoc(r)
    return x + PATCH // 2, y + PATCH // 2, score


def pick_spot(img, tx, ty):
    """The most detailed patch near (tx, ty): its centre."""
    best = None
    for y in range(ty - 60, ty + 61, 20):
        for x in range(tx - 60, tx + 61, 20):
            p = img[y - PATCH // 2:y + PATCH // 2, x - PATCH // 2:x + PATCH // 2]
            if p.shape == (PATCH, PATCH) and (best is None or p.std() > best[0]):
                best = (p.std(), x, y)
    return best[1], best[2]


def main():
    cal = load_calibration()
    rig = Rig()
    w, h = rig.size
    cx0, cy0 = w // 2, h // 2
    results, last = [], None
    try:
        # pictures at the centre and nudged 3 deg: spots that do not move
        # are on something fixed to the camera (cable, bracket): not usable
        rig.centre()
        home, home_raw = rig.still_gray(n=16, with_raw=True)
        rig.move_by(3, 3)
        nudged = rig.still_gray(n=16)
        for ox, oy in TARGETS:
            tx, ty = pick_spot(home, cx0 + ox, cy0 + oy)
            patch = home[ty - PATCH // 2:ty + PATCH // 2,
                         tx - PATCH // 2:tx + PATCH // 2].copy()
            bright = home_raw[ty - PATCH // 2:ty + PATCH // 2,
                              tx - PATCH // 2:tx + PATCH // 2].mean()
            if bright < MIN_BRIGHTNESS:
                print("target (%+4d,%+4d): too dark to see (brightness %.1f "
                      "of 255), skipped" % (ox, oy, bright))
                continue
            nx, ny, _ = find(nudged, patch)
            if abs(nx - tx) + abs(ny - ty) < 20:
                print("target (%+4d,%+4d): spot does not move with the "
                      "camera, skipped" % (ox, oy))
                continue
            rig.centre()
            rig.fresh_frame()
            line = "target (%+4d,%+4d) spot at (%4d,%3d):" % (ox, oy, tx, ty)
            x, y, errs = tx, ty, []
            for _ in range(MAX_MOVES):
                dpan, dtilt = correction(cal, x, y, w, h, DEAD_BAND)
                if dpan == dtilt == 0:
                    break
                rig.move_by(dpan, dtilt)
                img = rig.still_gray(n=16)
                x, y, score = find(img, patch)
                if score < MIN_SCORE:
                    line += "  spot lost (match %.2f)" % score
                    errs.append(float("inf"))
                    break
                errs.append(np.hypot(x - cx0, y - cy0))
                line += "  %+5.1f %+5.1f deg -> %3.0f px" % (dpan, dtilt, errs[-1])
            print(line)
            results.append(errs)
            last = (img, x, y)
    finally:
        rig.centre()
        rig.close()
    if not results:
        sys.exit("error: no usable target")
    img, x, y = last
    out = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    cv2.drawMarker(out, (cx0, cy0), (0, 0, 255), cv2.MARKER_CROSS, 60, 2)
    cv2.rectangle(out, (x - PATCH // 2, y - PATCH // 2),
                  (x + PATCH // 2, y + PATCH // 2), (0, 255, 0), 2)
    cv2.imwrite("/tmp/aim_test.jpg", out)
    first = [e[0] for e in results]
    final = [e[-1] for e in results]
    moves = [len(e) for e in results]
    print("after the first move: mean %.0f px, worst %.0f px"
          % (np.mean(first), max(first)))
    print("at the end: mean %.0f px, worst %.0f px, %.1f moves on average"
          % (np.mean(final), max(final), np.mean(moves)))
    ok = max(final) <= PASS_PX
    print("PASS" if ok else "FAIL", "(hit = within %d px of the centre; "
          "picture is %dx%d)" % (PASS_PX, w, h))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
