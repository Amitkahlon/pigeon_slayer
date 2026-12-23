#!/usr/bin/env python3
"""Manual pan-tilt control.

  Arrows       one step per press (holding repeats it)
  Commands     just type one and press Enter (Backspace edits, Esc clears)
  q / Ctrl+C   quit (servos are switched off); q only when nothing is typed

Movement stops at the borders saved in pantilt_config.json. To move a border
outwards: borders-off, steer past it, set the border, borders-on.
"""
import os
import select
import sys
import termios
import time
import tty

from pantilt_controller import (AXIS_NAMES, HARD_LIMITS, PAN, TILT,
                                PanTiltHat, clamp, config_problem,
                                load_config, save_config)

# Speed presets: step size in degrees, and while an arrow is held, at most
# one step every "interval" seconds. 10 and 20 degree steps are smooth on
# these servos; smaller steps make them stick.
PRESETS = {
    "slow":   {"step": 10, "interval": 0.5},
    "normal": {"step": 10, "interval": 0.25},
    "fast":   {"step": 20, "interval": 0.2},
}
START_PRESET = "normal"

LEFT, RIGHT, UP, DOWN = b"\x1b[D", b"\x1b[C", b"\x1b[A", b"\x1b[B"
# arrow: (servo, direction). On this mount a bigger tilt angle = down.
ARROWS = {
    UP: (TILT, -1),
    DOWN: (TILT, +1),
    LEFT: (PAN, +1),
    RIGHT: (PAN, -1),
}
SIDE = {ARROWS[LEFT]: "left", ARROWS[RIGHT]: "right",
        ARROWS[UP]: "up", ARROWS[DOWN]: "down"}

COMMANDS = {
    "set-left-border": "save the current position as the left border",
    "set-right-border": "save the current position as the right border",
    "set-up-border": "save the current position as the upper border",
    "set-down-border": "save the current position as the lower border",
    "set-center": "save the current position as the centre",
    "go-center": "go to the centre",
    "go-left": "go to the left border (one direct move)",
    "go-right": "go to the right border (one direct move)",
    "go-up": "go to the upper border (one direct move)",
    "go-down": "go to the lower border (one direct move)",
    "slow": "10 deg steps, held: one every 0.5 s",
    "normal": "10 deg steps, held: one every 0.25 s",
    "fast": "20 deg steps, held: one every 0.2 s",
    "borders-off": "ignore the borders (only the hard limits apply)",
    "borders-on": "stop at the borders again",
}
BORDER_ARROW = {"set-left-border": LEFT, "set-right-border": RIGHT,
                "set-up-border": UP, "set-down-border": DOWN}
GO_ARROW = {"go-left": LEFT, "go-right": RIGHT, "go-up": UP, "go-down": DOWN}


def commands_help():
    return "Commands:\n" + "\n".join(
        "  %-17s %s" % (name, text) for name, text in COMMANDS.items())


def summary(config):
    return "  ".join("%s %.1f..%.1f centre %.1f" % (
        AXIS_NAMES[ch], config[ch]["min"], config[ch]["max"],
        config[ch]["centre"]) for ch in (PAN, TILT))


def read_key(fd):
    """One key as bytes; arrow keys arrive as 3 bytes (ESC [ A)."""
    data = os.read(fd, 1)
    if data == b"\x1b":
        while len(data) < 3 and select.select([fd], [], [], 0.05)[0]:
            data += os.read(fd, 1)
    return data


class Controller:
    def __init__(self, hat, log):
        self.hat = hat
        self.log = log                       # prints a line above the status
        self.config = load_config()
        self.preset = START_PRESET
        self.typing = ""                     # command being typed
        self.note = ""
        self.borders_on = True
        self.last_step = {PAN: 0.0, TILT: 0.0}
        self.angle = {ch: hat.move(ch, self.config[ch]["centre"])
                      for ch in (PAN, TILT)}

    # ---- keys -------------------------------------------------------------

    def handle_key(self, key):
        """Return False to quit. Arrows move; letters build a command."""
        if key in ARROWS:
            self.step(*ARROWS[key])
        elif key == b"\x03":                         # Ctrl+C
            return False
        elif key in (b"q", b"Q") and not self.typing:
            return False                             # q on its own: quit
        elif key in (b"\r", b"\n"):                  # Enter: run the command
            text, self.typing = self.typing.strip().lower(), ""
            if text:
                self.log("> " + text)
                self.run(text)
        elif key == b"\x1b":                         # Esc: clear
            self.typing = ""
        elif key in (b"\x7f", b"\x08"):              # Backspace
            self.typing = self.typing[:-1]
        elif len(key) == 1 and 32 <= key[0] < 127:
            self.typing += key.decode()
        return True

    # ---- moving -----------------------------------------------------------

    def step(self, ch, sign):
        """One step that way, stopping at the border (or the hard limit)."""
        p = PRESETS[self.preset]
        now = time.monotonic()
        if now - self.last_step[ch] < p["interval"]:
            return                                   # held key: not yet
        self.last_step[ch] = now
        wanted = self.angle[ch] + sign * p["step"]
        new, self.note = wanted, ""
        if self.borders_on:
            # Outside a border (borders just switched on)? Then only moving
            # back inside is allowed, with no sudden jump to the border.
            lo = min(self.config[ch]["min"], self.angle[ch])
            hi = max(self.config[ch]["max"], self.angle[ch])
            if not lo <= new <= hi:
                new = clamp(new, lo, hi)
                self.note = "border reached (%s)" % SIDE[(ch, sign)]
        self.angle[ch] = self.hat.move(ch, new)      # clamps to hard limits
        if self.angle[ch] != new:
            self.note = "SAFETY LIMIT (%s)" % SIDE[(ch, sign)]

    # ---- commands ---------------------------------------------------------

    def run(self, name):
        if not name:
            return
        if name not in COMMANDS:
            self.log("unknown command '%s'" % name)
            self.log(commands_help())
        elif name in BORDER_ARROW:
            self.set_border(*ARROWS[BORDER_ARROW[name]])
        elif name == "set-center":
            self.set_centre()
        elif name in GO_ARROW:
            ch, sign = ARROWS[GO_ARROW[name]]
            border = self.config[ch]["max" if sign > 0 else "min"]
            self.angle[ch] = self.hat.move(ch, border)
            self.note = ""
            self.log("at the %s border: %s %.1f"
                     % (SIDE[(ch, sign)], AXIS_NAMES[ch], self.angle[ch]))
        elif name == "go-center":
            for ch in (PAN, TILT):
                self.angle[ch] = self.hat.move(ch, self.config[ch]["centre"])
            self.note = ""
            self.log("at the centre: pan %.1f, tilt %.1f"
                     % (self.angle[PAN], self.angle[TILT]))
        elif name in ("borders-off", "borders-on"):
            self.borders_on = name == "borders-on"
            self.note = ""
            self.log("borders %s" % ("ON: movement stops at the borders"
                                     if self.borders_on else
                                     "OFF: only the hard limits apply"))
        else:
            self.preset = name
            p = PRESETS[name]
            self.log("speed: %s (%d deg steps, held: one every %.2f s)"
                     % (name, p["step"], p["interval"]))

    def set_border(self, ch, sign):
        side, axis = SIDE[(ch, sign)], AXIS_NAMES[ch]
        key = "max" if sign > 0 else "min"
        here = round(self.angle[ch], 1)
        centre = self.config[ch]["centre"]
        if (key == "max" and here <= centre) or (key == "min" and here >= centre):
            self.log("NOT updated: a %s border must be further %s than the "
                     "centre (%s %.1f), you are at %.1f. Move %s first."
                     % (side, side, axis, centre, here, side))
            return
        old = self.config[ch][key]
        new = {c: dict(v) for c, v in self.config.items()}
        new[ch][key] = here
        self.save(new, "%s border updated: %s %.1f -> %.1f"
                  % (side, axis, old, here))

    def set_centre(self):
        new = {c: dict(v) for c, v in self.config.items()}
        lines = []
        for ch in (PAN, TILT):
            here = round(self.angle[ch], 1)
            lines.append("%s %.1f -> %.1f"
                         % (AXIS_NAMES[ch], new[ch]["centre"], here))
            new[ch]["centre"] = here
        self.save(new, "centre updated: " + ", ".join(lines))

    def save(self, new, message):
        problem = config_problem(new)
        if problem:
            self.log("NOT updated: " + problem)
            return
        self.config = new
        save_config(new)
        self.log(message)
        self.log("  now: " + summary(new))

    # ---- display ----------------------------------------------------------

    def status(self):
        note = self.note
        if not self.borders_on:
            note = ("BORDERS OFF  " + note).strip()
        line = (" pan %5.1f  tilt %5.1f  [%s]  %s"
                % (self.angle[PAN], self.angle[TILT], self.preset, note))
        if self.typing:
            line = "%-58s > %s" % (line.rstrip(), self.typing)
        return line


def main():
    if not sys.stdin.isatty():
        sys.exit("run this from a terminal")
    print(__doc__)
    print(commands_help())
    print()
    print("Now: " + summary(load_config()))
    print()

    shown = [None]

    def log(text):
        sys.stdout.write("\r\033[K" + text.replace("\n", "\r\n") + "\r\n")
        sys.stdout.flush()
        shown[0] = None                      # redraw the status line

    fd = sys.stdin.fileno()
    old_term = termios.tcgetattr(fd)
    # The hat enforces only the hard limits; the Controller adds the borders,
    # so borders-off can let you steer past them.
    with PanTiltHat(limits=HARD_LIMITS) as hat:   # servos off on exit
        try:
            tty.setcbreak(fd)                # keys arrive at once
            ctl = Controller(hat, log)
            while True:
                if select.select([fd], [], [], 0.1)[0]:
                    if not ctl.handle_key(read_key(fd)):
                        break
                line = ctl.status()
                if line != shown[0]:
                    sys.stdout.write("\r\033[K" + line)
                    sys.stdout.flush()
                    shown[0] = line
        except KeyboardInterrupt:
            pass
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_term)
            print("\nservos off, bye")


if __name__ == "__main__":
    main()
