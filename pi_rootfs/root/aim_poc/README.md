# Aiming proof of concept

Turns the pan-tilt so the camera centre points at the detected bird.
Python, to try the idea; the real version belongs in the C control app,
fed by the vision messages (`/tmp/pigeon_vision.sock`).

| File | What it is |
|---|---|
| `aim.py` | The math: pixels from the centre -> servo degrees (`atan(e / f)`) |
| `aimer.py` | When to aim: conf >= 0.65 in 2 frames, settle 700 ms, dead band |
| `rig.py` | Camera + pan-tilt together; settled ("fresh") frames |
| `calibrate_aim.py` | Measures pixels per degree -> `aim_calibration.json` |
| `aim_test.py` | Self-test without a bird: aims at spots of the room |
| `bird_aimer.py` | The live program (`--dry-run` = no servo moves) |
| `tests/` | PC/Pi tests, including a simulated pan-tilt with the real model |

## Use

    cd /root/aim_poc
    ./calibrate_aim.py          # once (and after the camera mount changes)
    ./aim_test.py               # check: PASS = spots end within 40 px
    ./bird_aimer.py             # aim at birds; watch http://10.10.0.17:8080/

Calibration and the self-test need a lit, still scene with some detail.
Measured 2026-12-23: pan 15.6 px per degree, tilt -13.3 px per degree
(focal lengths +890 / -764 px).

## What we learned

- One direct move gets close; the rest is closed in 1-2 more moves from
  the new picture (tracking does this anyway). Self-test: 4 of 4 visible
  spots ended within 4-21 px.
- The pan axis creeps a little in one direction on every move (tilt does
  not): check the servo horn screw, that the unit cannot turn on the
  table, and that the camera cable does not pull. Aiming from the current
  picture each time hides this, but a fixed mount is better.
- In a dark room (brightness < 3 of 255) there is nothing to aim at.
