"""Aim math: where is the bird in the picture -> how far to turn the servos.

The camera sits on the pan-tilt, so turning the servos moves the picture.
For a point `e` pixels from the centre, the angle to it is atan(e / f),
where f is the lens focal length in pixels. calibrate_aim.py measures f
by turning a known angle and seeing how far the picture moves. f carries a
sign: it says which way the picture moves when the servo angle grows.
"""
import json
import math
import os
from typing import NamedTuple

CAL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "aim_calibration.json")


class AimCalibration(NamedTuple):
    fx: float    # pan: picture moves fx*tan(d) px right when pan grows d deg
    fy: float    # tilt: picture moves fy*tan(d) px down when tilt grows d deg


def fit_focal(turn_deg, shift_px):
    """Focal length (signed) from one turn and the picture shift it gave."""
    if abs(shift_px) < 2:
        raise ValueError("the picture did not move (%.1f px)" % shift_px)
    return shift_px / math.tan(math.radians(turn_deg))


def correction(cal, cx, cy, img_w, img_h, dead_band):
    """Servo change (dpan, dtilt) in degrees that brings (cx, cy) to the
    picture centre. An offset within dead_band pixels gives 0 on that axis."""
    ex = cx - img_w / 2
    ey = cy - img_h / 2
    # the point must move by -e, so turn by the angle that shifts it -e
    dpan = 0.0 if abs(ex) <= dead_band else math.degrees(math.atan(-ex / cal.fx))
    dtilt = 0.0 if abs(ey) <= dead_band else math.degrees(math.atan(-ey / cal.fy))
    return dpan, dtilt


def load_calibration(path=CAL_FILE):
    with open(path) as f:
        d = json.load(f)
    return AimCalibration(float(d["fx"]), float(d["fy"]))


def save_calibration(cal, path=CAL_FILE):
    with open(path, "w") as f:
        json.dump({"fx": round(cal.fx, 1), "fy": round(cal.fy, 1)}, f, indent=2)
        f.write("\n")
