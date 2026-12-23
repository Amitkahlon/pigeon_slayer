#!/usr/bin/env python3
"""Find birds: live from the camera, or in a photo.

    ./bird_detector.py                    camera: live view + messages to the C app
    ./bird_detector.py --image bird.jpg   photo: print the birds, write bird_detected.jpg
"""
import argparse
import os
import sys

import cv2

from bird_model import BirdModel
from bird_view import annotate

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL = os.path.join(HERE, "models",
                             "object_detection_nanodet_2022nov.onnx")


class UserError(Exception):
    """A problem to report in one line, without a traceback."""


def load_model(args):
    try:
        return BirdModel(args.model, kind=args.kind, conf=args.conf)
    except cv2.error as e:
        msg = str(e).strip().splitlines()[-1] if str(e).strip() else ""
        raise UserError("cannot load model %s (%s)" % (args.model, msg))


def run_image(path, model):
    """Detect birds in a photo; print them; write <name>_detected.jpg."""
    frame = cv2.imread(path)
    if frame is None:
        raise UserError("cannot read %s (missing, or not a picture)" % path)
    dets = model.detect(frame)
    for d in dets:
        print("bird cx=%d cy=%d w=%d h=%d conf=%.2f"
              % (d.cx, d.cy, d.w, d.h, d.conf))
    if not dets:
        print("no birds")
    stem, _ = os.path.splitext(path)
    out = stem + "_detected.jpg"
    cv2.imwrite(out, annotate(frame, dets))
    print("wrote", out)
    return dets


def run_camera(args, model):
    raise UserError("camera mode: not implemented yet")


def main():
    ap = argparse.ArgumentParser(description="Find birds in the camera "
                                 "picture or in a photo.")
    ap.add_argument("--image", help="detect in this photo instead of the camera")
    ap.add_argument("--conf", type=float, default=0.5,
                    help="lowest confidence reported (default 0.5)")
    ap.add_argument("--port", type=int, default=8080,
                    help="live view port (default 8080)")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="ONNX model file")
    ap.add_argument("--kind", default="nanodet", choices=("nanodet", "yolox"),
                    help="model type (default nanodet)")
    ap.add_argument("--no-view", action="store_true",
                    help="no live view web server")
    args = ap.parse_args()
    try:
        if args.image and not os.path.isfile(args.image):
            raise UserError("cannot read %s (no such file)" % args.image)
        model = load_model(args)
        if args.image:
            run_image(args.image, model)
        else:
            run_camera(args, model)
    except UserError as e:
        sys.exit("error: %s" % e)


if __name__ == "__main__":
    main()
