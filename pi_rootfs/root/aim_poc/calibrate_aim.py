#!/usr/bin/env python3
"""Measure how far the picture moves when the servos turn (Pi only).

For each servo: picture at centre-TURN and at centre+TURN, both reached
from the same side (cheap servos stop ~2 deg differently depending on the
side they come from), then the shift between them by phase correlation.
Saves the focal lengths to aim_calibration.json.
Point the camera at a still scene with some detail and keep out of it.
"""
import sys

from aim import AimCalibration, fit_focal, save_calibration, CAL_FILE
from rig import PAN, TILT, Rig, shift

STEP = 3.0           # degrees between pictures (small: they overlap a lot)
STEPS = 4            # from -6 to +6 degrees around the centre
APPROACH = 4.0       # come to each position from this many degrees below
MIN_MATCH = 0.05     # phase correlation response below this = no match


def picture_at(rig, pan, tilt):
    rig.move_to(pan - APPROACH, tilt - APPROACH)
    rig.fresh_frame()
    rig.move_to(pan, tilt)
    return rig.still_gray(n=16)


def measure(rig, axis):
    """Pixels per degree on one axis: median over the steps that matched."""
    c = rig.config
    per_deg = []
    prev = None
    for i in range(STEPS + 1):
        d = -STEP * STEPS / 2 + i * STEP
        dp, dt = (d, 0) if axis == "pan" else (0, d)
        img = picture_at(rig, c[PAN]["centre"] + dp, c[TILT]["centre"] + dt)
        if prev is not None:
            dx, dy, match = shift(prev, img)
            moved = dx if axis == "pan" else dy
            ok = match >= MIN_MATCH
            print("  %-4s step to %+4.1f deg: moved %+6.1f px  match %.2f%s"
                  % (axis, d, moved, match, "" if ok else "  (ignored)"))
            if ok:
                per_deg.append(moved / STEP)
        prev = img
    if len(per_deg) < 2:
        sys.exit("error: %s: too few steps matched (scene too dark or too "
                 "plain?)" % axis)
    per_deg.sort()
    med = per_deg[len(per_deg) // 2]
    spread = max(abs(v - med) for v in per_deg)
    print("%-4s %+.1f px per degree (steps differ by up to %.1f)"
          % (axis, med, spread))
    return med


def main():
    rig = Rig()
    try:
        px = {axis: measure(rig, axis) for axis in ("pan", "tilt")}
        rig.centre()
        # near the centre, a 1 degree turn moves the picture f*tan(1 deg) px
        cal = AimCalibration(fit_focal(1.0, px["pan"]), fit_focal(1.0, px["tilt"]))
        save_calibration(cal)
        print("focal lengths: pan %+.0f px, tilt %+.0f px; saved %s"
              % (cal.fx, cal.fy, CAL_FILE))
    finally:
        rig.close()


if __name__ == "__main__":
    main()
