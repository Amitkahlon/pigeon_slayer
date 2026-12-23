#!/usr/bin/env python3
"""Proof of concept: point the camera centre at a bird (Pi only).

    ./bird_aimer.py              aim for real (servos move)
    ./bird_aimer.py --dry-run    only print the moves it would make

Needs aim_calibration.json (./calibrate_aim.py). Live view with the aim
cross: http://<pi-address>:8080/
"""
import argparse
import os
import sys
import time

import cv2

from aim import CAL_FILE, load_calibration
from aimer import Aimer
from rig import ROOT, Rig, now_ms

sys.path.insert(0, os.path.join(ROOT, "vision"))
from bird_model import BirdModel        # noqa: E402
from bird_view import annotate          # noqa: E402
from live_view import LiveView          # noqa: E402

MODEL = os.path.join(ROOT, "vision", "models",
                     "object_detection_nanodet_2022nov.onnx")


def aim_status(dets, move, args, w, h, aimer, t_ms):
    """One line: what the aimer is doing and why."""
    if move:
        return "AIMING: turn pan %+.1f tilt %+.1f" % move
    if t_ms < aimer.moved_at + aimer.settle_ms:
        return "waiting for the camera to stop moving"
    if not dets:
        return "no bird"
    best = max(dets, key=lambda d: d.conf)
    if best.conf < args.conf:
        return "bird %.2f too unsure (needs %.2f)" % (best.conf, args.conf)
    off = max(abs(best.cx - w / 2), abs(best.cy - h / 2))
    if off <= args.dead_band:
        return "ON TARGET (bird %.0f px from centre)" % off
    return "bird %.2f seen, confirming (needs 2 frames in a row)" % best.conf


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true",
                    help="do not move the servos, only print the moves")
    ap.add_argument("--conf", type=float, default=0.65,
                    help="confidence needed to aim (default 0.65)")
    ap.add_argument("--dead-band", type=int, default=30,
                    help="no move if the bird is this close to the centre, "
                         "pixels (default 30)")
    ap.add_argument("--seconds", type=float, default=0,
                    help="stop after this long (default: run until Ctrl+C)")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()

    try:
        cal = load_calibration()
    except (OSError, ValueError, KeyError):
        sys.exit("error: no calibration in %s: run ./calibrate_aim.py first"
                 % CAL_FILE)
    model = BirdModel(MODEL, conf=0.5)
    rig = Rig(servos=not args.dry_run)
    w, h = rig.size
    aimer = Aimer(cal, w, h, conf=args.conf, confirm=2,
                  dead_band=args.dead_band)
    view = LiveView(args.port)
    view.start()
    print("aiming%s (Ctrl+C to stop); live view on port %d"
          % (" - DRY RUN, servos stay still" if args.dry_run else "",
             args.port))
    start, frames, moves = time.monotonic(), 0, 0
    last_status, last_print = "", 0.0
    try:
        while not args.seconds or time.monotonic() - start < args.seconds:
            f = rig.cam.latest(timeout=2.0)
            if f is None:
                sys.exit("error: camera stopped sending frames")
            dets = model.detect(f.image)
            frames += 1
            move = aimer.update(f.t_ms, dets, now_ms())
            if move:
                b = max((d for d in dets if d.conf >= args.conf),
                        key=lambda d: d.conf)
                pan, tilt = rig.move_by(*move)
                moves += 1
                print("bird at (%d,%d) conf %.2f -> turn pan %+.1f tilt %+.1f"
                      " deg -> now pan %.1f tilt %.1f"
                      % (b.cx, b.cy, b.conf, move[0], move[1], pan, tilt),
                      flush=True)
            status = aim_status(dets, move, args, w, h, aimer, f.t_ms)
            if status != last_status or time.monotonic() - last_print > 1:
                if status != last_status:
                    print(status, flush=True)
                last_status, last_print = status, time.monotonic()
            pic = annotate(f.image, dets)
            cv2.drawMarker(pic, (w // 2, h // 2), (0, 0, 255),
                           cv2.MARKER_CROSS, 50, 2)
            for color, thick in (((0, 0, 0), 6), ((0, 255, 255), 2)):
                cv2.putText(pic, status, (10, h - 20), cv2.FONT_HERSHEY_SIMPLEX,
                            1.2, color, thick, cv2.LINE_AA)
            ok, jpg = cv2.imencode(".jpg", cv2.resize(pic, (640, 360)),
                                   [cv2.IMWRITE_JPEG_QUALITY, 75])
            if ok:
                view.update(jpg.tobytes())
    except KeyboardInterrupt:
        print()
    finally:
        view.stop()
        rig.close()
    print("%d frames in %.0f s, %d moves"
          % (frames, time.monotonic() - start, moves))


if __name__ == "__main__":
    main()
