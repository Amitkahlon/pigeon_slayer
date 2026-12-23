"""Driver for the Waveshare Pan-Tilt HAT (PCA9685 servo chip on I2C bus 1).

    with PanTiltHat() as hat:
        hat.move(PAN, 90)       # degrees, always kept inside the borders
        hat.move(TILT, 60)
    # leaving the "with" block switches both servos off

Two kinds of limits:
  - HARD_LIMITS: fixed in this file, the outer safety range. Nothing ever
    goes past them, not even the configuration tool.
  - Borders + centre: set with manual_pantilt_control.py and saved in
    pantilt_config.json. Normal programs are kept inside the borders.

How the chip makes a servo pulse:
  - It counts 0..4095 in a loop, 50 times a second (one loop = 20 ms).
  - For each channel we write the count where the pulse goes OFF.
  - Servos read the pulse length: 0.5 ms = 0 deg ... 2.5 ms = 180 deg.
"""
import json
import os
import time

from smbus2 import SMBus

I2C_BUS = 1
ADDR = 0x40          # PCA9685 address on the HAT

PAN = 1              # channel 1: left / right
TILT = 0             # channel 0: up / down (a bigger angle = down)
AXIS_NAMES = {PAN: "pan", TILT: "tilt"}

# Outer safety range, in degrees: (min, max). Never exceeded.
# The tilt arm jammed against its end stop at 180 deg, so tilt stays well
# below that. Change these only a few degrees at a time, watching the servo.
HARD_LIMITS = {
    PAN: (0, 180),
    TILT: (10, 130),
}

# Used when pantilt_config.json is missing or broken.
# Calibrated on the real HAT (2026-12-23), same values as pantilt_config.json.
# Pan: min = right border, max = left border.
# Tilt: min = up border, max = down border (a bigger tilt angle = down).
DEFAULT_CONFIG = {
    PAN: {"min": 11.7, "max": 174.4, "centre": 92.6},
    TILT: {"min": 54.1, "max": 130, "centre": 104.4},
}
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "pantilt_config.json")

# Smallest change sent to a servo while gliding, in degrees.
# Cheap servos ignore changes smaller than their "dead zone" (about 1 deg),
# so many tiny updates make them stick, lurch and stop. Sending bigger steps
# moves them smoothly. Tune with: ./pantilt_sweep.py --step N
MIN_STEP = 2.0

# PCA9685 registers (see the PCA9685 datasheet)
MODE1 = 0x00
MODE2 = 0x01
PRESCALE = 0xFE
LED0_ON_L = 0x06     # each channel has 4 registers, starting here


def clamp(angle, lo, hi):
    return max(lo, min(hi, angle))


def config_problem(config):
    """Return what is wrong with a config, or None if it is fine."""
    for ch, name in AXIS_NAMES.items():
        c = config[ch]
        hard_lo, hard_hi = HARD_LIMITS[ch]
        if not hard_lo <= c["min"] < c["max"] <= hard_hi:
            return "%s borders must be inside %d..%d" % (name, hard_lo, hard_hi)
        if not c["min"] <= c["centre"] <= c["max"]:
            return "%s centre must be between its borders" % name
    return None


def load_config():
    """Borders and centre from pantilt_config.json, or DEFAULT_CONFIG."""
    try:
        with open(CONFIG_FILE) as f:
            saved = json.load(f)
        config = {ch: {key: float(saved[name][key])
                       for key in ("min", "max", "centre")}
                  for ch, name in AXIS_NAMES.items()}
    except (OSError, ValueError, KeyError, TypeError):
        config = None                            # no file, or a broken one
    if config is None or config_problem(config):
        config = {ch: dict(c) for ch, c in DEFAULT_CONFIG.items()}
    return config


def save_config(config):
    with open(CONFIG_FILE, "w") as f:
        json.dump({name: {key: round(config[ch][key], 1)
                          for key in ("min", "max", "centre")}
                   for ch, name in AXIS_NAMES.items()}, f, indent=2)
        f.write("\n")


def angle_to_ticks(angle):
    pulse_us = 500 + angle * 2000 / 180          # 0.5 ms .. 2.5 ms
    return round(pulse_us * 4096 / 20000)        # 20 ms = 4096 ticks


class PanTiltHat:
    """limits: {channel: (min, max)}. By default, the saved borders.
    debug: a function that takes a text line; every pulse is then logged and
    read back from the chip to check it really arrived."""

    def __init__(self, limits=None, bus=I2C_BUS, debug=None):
        self.debug = debug
        if limits is None:
            config = load_config()
            limits = {ch: (config[ch]["min"], config[ch]["max"])
                      for ch in AXIS_NAMES}
        # Whatever is asked for, never go past the hard limits
        self.limits = {ch: (max(lo, HARD_LIMITS[ch][0]),
                            min(hi, HARD_LIMITS[ch][1]))
                       for ch, (lo, hi) in limits.items()}
        self.bus = SMBus(bus)
        self._last_ticks = {}
        # 50 Hz: prescale = 25 MHz / (4096 * 50) - 1 = 121
        self._write(MODE1, 0x10)                 # sleep, so prescale can be set
        self._write(PRESCALE, 121)
        self._write(MODE1, 0x20)                 # wake up, auto-increment on
        time.sleep(0.005)
        self._write(MODE1, 0xA0)                 # restart outputs
        # Outputs change at the end of an I2C transaction (OCH = 0),
        # totem-pole outputs (OUTDRV = 1): the chip's normal setting
        self._write(MODE2, 0x04)

    def _write(self, reg, value):
        self.bus.write_byte_data(ADDR, reg, value)

    def _set_channel(self, channel, off_high, off_low):
        # All 4 registers in ONE transaction: the chip applies them together.
        # Writing them one by one sent a garbage pulse (a big jerk) whenever
        # the value crossed a byte boundary (255 -> 256 ticks, about 67.5 deg).
        reg = LED0_ON_L + 4 * channel
        data = [0, 0, off_low, off_high]
        self.bus.write_i2c_block_data(ADDR, reg, data)
        if self.debug:
            back = [self.bus.read_byte_data(ADDR, reg + i) for i in range(4)]
            ticks = off_low | (off_high << 8)
            self.debug("chip ch%d %s ticks=%d (%.0f us)%s" % (
                channel, AXIS_NAMES[channel],
                ticks & 0xFFF, (ticks & 0xFFF) * 20000 / 4096,
                "" if back == data else "  READ-BACK MISMATCH: %s" % back))

    def move(self, channel, angle):
        """Move a servo. Returns the angle actually used (after clamping)."""
        angle = clamp(angle, *self.limits[channel])
        ticks = angle_to_ticks(angle)
        if self._last_ticks.get(channel) != ticks:   # skip if nothing changes
            self._set_channel(channel, ticks >> 8, ticks & 0xFF)
            self._last_ticks[channel] = ticks
        return angle

    def off(self, channel):
        """Stop the pulses: the servo stops pushing and goes limp."""
        self._set_channel(channel, 0x10, 0)          # 0x10 = "full off" bit
        self._last_ticks.pop(channel, None)

    def close(self):
        try:
            self.off(PAN)
            self.off(TILT)
        finally:
            self.bus.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
