"""Messages from the bird detector to the C control app.

One Unix datagram per processed frame, sent even when there is no bird:

    F <seq> <t_ms> <img_w> <img_h> <n>[ <cx> <cy> <w> <h> <conf>]...\\n

  seq          frame sequence number
  t_ms         capture time, CLOCK_MONOTONIC, milliseconds (1 decimal)
  img_w img_h  frame size the coordinates refer to
  n            number of birds, then per bird: box centre cx cy and size
               w h (integer pixels) and conf (0.00-1.00), best first

Example: F 1532 845123.4 1280 720 1 812 344 60 48 0.83

The receiver (the C app) binds SOCKET_PATH; the detector only sends. If no
receiver is bound, messages are dropped, so either side can (re)start first.
"""
import socket

from bird_model import Detection

SOCKET_PATH = "/tmp/pigeon_vision.sock"


def format_message(seq, t_ms, img_w, img_h, dets):
    parts = ["F %d %.1f %d %d %d" % (seq, t_ms, img_w, img_h, len(dets))]
    for d in dets:
        parts.append("%d %d %d %d %.2f" % (d.cx, d.cy, d.w, d.h, d.conf))
    return (" ".join(parts) + "\n").encode("ascii")


def parse_message(data):
    """(seq, t_ms, img_w, img_h, [Detection, ...]); ValueError if malformed."""
    fields = data.decode("ascii", "replace").split()
    if len(fields) < 6 or fields[0] != "F":
        raise ValueError("not a frame message: %r" % data[:40])
    seq, t_ms = int(fields[1]), float(fields[2])
    img_w, img_h, n = int(fields[3]), int(fields[4]), int(fields[5])
    rest = fields[6:]
    if n < 0 or len(rest) != 5 * n:
        raise ValueError("expected %d birds, got %d fields" % (n, len(rest)))
    dets = [Detection(int(rest[i]), int(rest[i + 1]), int(rest[i + 2]),
                      int(rest[i + 3]), float(rest[i + 4]))
            for i in range(0, len(rest), 5)]
    return seq, t_ms, img_w, img_h, dets


class Publisher:
    """Sends messages to the receiver's socket; never blocks or raises
    because the receiver is missing."""

    def __init__(self, path=SOCKET_PATH):
        self.path = path
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.sock.setblocking(False)

    def send(self, data):
        """True if delivered, False if nobody is listening (or it is full)."""
        try:
            self.sock.sendto(data, self.path)
            return True
        except (FileNotFoundError, ConnectionRefusedError,
                BlockingIOError):
            return False

    def close(self):
        self.sock.close()
