# Pan-tilt control

Code for the Waveshare Pan-Tilt HAT on the Raspberry Pi 5.

| File | What it is |
|---|---|
| `pantilt_controller.py` | Driver for the HAT's PCA9685 servo chip: hard limits, borders, centre |
| `manual_pantilt_control.py` | Keyboard control + configuration of borders and centre |
| `pantilt_sweep.py` | Fast test sweep between the borders (`--speed`, `--jump`, `--step`, `--rounds`, `--pan-only`, `--tilt-only`) |
| `pantilt_config.json` | Saved borders and centre (created on the Pi by the commands below) |

## Run it (on the Pi)

    cd ~/pantilt
    ./manual_pantilt_control.py

| Key | Action |
|---|---|
| Arrows | one step per press (holding repeats it) |
| typing | just type a command and press Enter (Backspace edits, Esc clears) |
| `q` / Ctrl+C | quit, servos switched off (`q` only when nothing is typed) |

| Command | What it does |
|---|---|
| `set-left-border` / `set-right-border` | save the current pan angle as that border |
| `set-up-border` / `set-down-border` | save the current tilt angle as that border |
| `set-center` | save the current position as the centre |
| `go-center` | go to the centre |
| `go-left` / `go-right` / `go-up` / `go-down` | go to that border in one direct move (the other axis stays) |
| `slow` | 10 deg steps, held: one every 0.5 s |
| `normal` (start) | 10 deg steps, held: one every 0.25 s |
| `fast` | 20 deg steps, held: one every 0.2 s |
| `borders-off` | ignore the borders, only the hard limits apply (status shows `BORDERS OFF`) |
| `borders-on` | stop at the borders again |

The `set-...` commands print the old and new value. A border must be further out
than the centre on its own side, otherwise it prints `NOT updated: ...` and changes nothing.
Movement stops at the borders. To move a border **outwards**: `borders-off`, steer past
it, run the `set-...` command, then `borders-on`. Switching borders back on while outside
does not jump: you can only step back inside.

Why steps and no gliding: cheap analog servos push weakly when the target is only a
little ahead, so gliding sticks and lurches. Steps of 10-20 deg are smooth.

## Two kinds of limits

- **Hard limits** (`HARD_LIMITS` in `pantilt_controller.py`): pan 0-180, tilt 10-130. Never exceeded, by anything.
  The tilt arm jammed at 180 deg; widen only a few degrees at a time, watching the servo.
- **Borders** (`pantilt_config.json`): movement stops there, in `manual_pantilt_control.py` and in
  normal programs (e.g. future camera tracking). The status line shows `border reached (...)`.
  To make a border **wider**, use `borders-off` (see above).

## How it gets onto the Pi

`pi_rootfs/` is laid out like the Pi's filesystem (`pi_rootfs/root/pantilt` = `/root/pantilt`).
The Buildroot defconfig lists it as a rootfs overlay, so `make` puts it in the image.
For quick tests, copy over SSH instead:

    scp -O *.py root@10.10.0.17:/root/pantilt/

`pantilt_config.json` only exists on the Pi. Flashing a new image loses it, so send the
final numbers to be made the defaults (`DEFAULT_CONFIG` in `pantilt_controller.py`).
