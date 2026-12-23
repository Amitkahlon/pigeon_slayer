#!/usr/bin/env python3
"""Fast test sweep: right -> left -> right, then up -> down -> up.

The end points are the saved borders (pantilt_config.json), so it never
leaves the safe range. Servos are switched off at the end or on Ctrl+C.

Usage:
  ./pantilt_sweep.py                 # 120 deg/s, 1 round
  ./pantilt_sweep.py --speed 200     # faster (deg/s, 10..300)
  ./pantilt_sweep.py --jump          # jump straight to each end (servo's top speed)
  ./pantilt_sweep.py --jump --step 10   # cross the range in 10 deg jumps
  ./pantilt_sweep.py --rounds 3      # repeat 3 times
  ./pantilt_sweep.py --step 3        # glide in 3 deg steps (try 0.5, 1, 2, 3, 5)
  ./pantilt_sweep.py --pan-only / --tilt-only
"""
import argparse
import time

from pantilt_controller import (AXIS_NAMES, MIN_STEP, PAN, TILT, PanTiltHat,
                                load_config)

TICK = 0.02            # 50 updates a second, the same rate as the servo pulses
JUMP_WAIT = 0.6        # seconds to wait at each end in --jump mode


def glide(hat, channel, start, end, speed, step):
    """Move from start to end at speed deg/s, sending steps of >= step deg."""
    distance = abs(end - start)
    duration = distance / speed
    t0 = time.monotonic()
    sent = start
    while True:
        done = min(1.0, (time.monotonic() - t0) / duration) if duration else 1.0
        angle = start + (end - start) * done
        if done >= 1.0 or abs(angle - sent) >= step:
            sent = hat.move(channel, angle)
        if done >= 1.0:
            return
        time.sleep(TICK)


def hop(hat, channel, start, end, size):
    """Cross from start to end in jumps of size degrees."""
    n = max(1, round(abs(end - start) / size))
    for i in range(1, n + 1):
        hat.move(channel, start + (end - start) * i / n)
        time.sleep(max(0.15, size / 100))    # time for the servo to get there


def main():
    parser = argparse.ArgumentParser(
        description="Fast pan/tilt test sweep between the saved borders.")
    parser.add_argument("--speed", type=float, default=120,
                        help="degrees per second (10..300, default 120)")
    parser.add_argument("--jump", action="store_true",
                        help="jump straight to each end instead of gliding")
    parser.add_argument("--rounds", type=int, default=1,
                        help="how many times to repeat (default 1)")
    parser.add_argument("--step", type=float, default=None,
                        help="gliding: smallest step sent, in degrees (default "
                             "%.1f, MIN_STEP in pantilt_controller.py); with --jump: "
                             "jump this many degrees at a time (default: "
                             "straight to the end)" % MIN_STEP)
    axes = parser.add_mutually_exclusive_group()
    axes.add_argument("--pan-only", action="store_true")
    axes.add_argument("--tilt-only", action="store_true")
    args = parser.parse_args()
    speed = max(10.0, min(300.0, args.speed))

    config = load_config()
    centre = {ch: config[ch]["centre"] for ch in (PAN, TILT)}
    # (axis, name of the first end, angle, name of the other end, angle)
    # pan: min = right, max = left / tilt: min = up, max = down
    moves = []
    if not args.tilt_only:
        moves.append((PAN, "right", config[PAN]["min"], "left", config[PAN]["max"]))
    if not args.pan_only:
        moves.append((TILT, "up", config[TILT]["min"], "down", config[TILT]["max"]))

    print("Borders: pan %.1f (right) .. %.1f (left), tilt %.1f (up) .. %.1f (down)"
          % (config[PAN]["min"], config[PAN]["max"],
             config[TILT]["min"], config[TILT]["max"]))
    if args.jump:
        mode = ("jump in %.1f deg jumps" % args.step if args.step
                else "jump straight to each end")
    else:
        args.step = args.step or MIN_STEP
        mode = "glide %.0f deg/s in %.1f deg steps" % (speed, args.step)
    print("Mode: %s, %d round(s). Ctrl+C stops." % (mode, args.rounds))

    with PanTiltHat() as hat:          # held to the borders; off on exit
        try:
            for ch in (PAN, TILT):     # start from the centre
                hat.move(ch, centre[ch])
            time.sleep(0.8)
            for rnd in range(1, args.rounds + 1):
                for ch, name_a, a, name_b, b in moves:
                    other = TILT if ch == PAN else PAN
                    hat.move(other, centre[other])     # other axis centred
                    path = [(centre[ch], a, name_a), (a, b, name_b),
                            (b, a, name_a), (a, centre[ch], "centre")]
                    for start, end, label in path:
                        print("round %d  %-4s -> %-6s (%.1f deg)"
                              % (rnd, AXIS_NAMES[ch], label, end))
                        if args.jump and args.step:
                            hop(hat, ch, start, end, args.step)
                        elif args.jump:
                            hat.move(ch, end)
                            time.sleep(JUMP_WAIT)
                        else:
                            glide(hat, ch, start, end, speed, args.step)
                            time.sleep(0.2)
        except KeyboardInterrupt:
            print("\nstopped")
    print("servos off, done")


if __name__ == "__main__":
    main()
