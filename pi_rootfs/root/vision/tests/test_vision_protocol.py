"""Tests for vision_protocol.py: the message format and the socket."""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from bird_model import Detection  # noqa: E402
from vision_protocol import (SOCKET_PATH, Publisher, format_message,  # noqa: E402
                             parse_message)

EXAMPLE = b"F 1532 845123.4 1280 720 1 812 344 60 48 0.83\n"


class FormatTest(unittest.TestCase):
    def test_socket_path(self):
        self.assertEqual(SOCKET_PATH, "/tmp/pigeon_vision.sock")

    def test_format_example(self):
        msg = format_message(1532, 845123.4, 1280, 720,
                             [Detection(812, 344, 60, 48, 0.83)])
        self.assertEqual(msg, EXAMPLE)

    def test_format_no_bird(self):
        self.assertEqual(format_message(7, 10.0, 1280, 720, []),
                         b"F 7 10.0 1280 720 0\n")

    def test_format_rounds(self):
        msg = format_message(1, 12.3456, 640, 480,
                             [Detection(1, 2, 3, 4, 0.876)])
        self.assertEqual(msg, b"F 1 12.3 640 480 1 1 2 3 4 0.88\n")

    def test_round_trip(self):
        dets = [Detection(812, 344, 60, 48, 0.83),
                Detection(100, 50, 20, 18, 0.61)]
        seq, t_ms, w, h, back = parse_message(
            format_message(9, 1000.5, 1280, 720, dets))
        self.assertEqual((seq, t_ms, w, h), (9, 1000.5, 1280, 720))
        self.assertEqual(back, dets)

    def test_parse_rejects_garbage(self):
        for bad in (b"hello\n", b"F 1 2.0 3 4 1 5 6\n", b"F x 2 3 4 0\n"):
            with self.assertRaises(ValueError, msg=bad):
                parse_message(bad)


class SocketTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "vision.sock")

    def tearDown(self):
        shutil.rmtree(self.dir)

    def receiver(self):
        r = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        r.bind(self.path)
        r.settimeout(1)
        return r

    def test_send_without_receiver(self):
        p = Publisher(self.path)
        self.assertFalse(p.send(b"x\n"))
        p.close()

    def test_send_received(self):
        r = self.receiver()
        p = Publisher(self.path)
        self.assertTrue(p.send(EXAMPLE))
        self.assertEqual(r.recv(4096), EXAMPLE)
        r.close()
        p.close()

    def test_receiver_restarts(self):
        p = Publisher(self.path)
        r = self.receiver()
        self.assertTrue(p.send(b"one\n"))
        self.assertEqual(r.recv(4096), b"one\n")
        r.close()                      # the C app stops (file left behind)
        self.assertFalse(p.send(b"lost\n"))
        os.unlink(self.path)           # ... and is gone
        self.assertFalse(p.send(b"lost\n"))
        r = self.receiver()            # the C app starts again
        self.assertTrue(p.send(b"two\n"))
        self.assertEqual(r.recv(4096), b"two\n")
        r.close()
        p.close()


@unittest.skipUnless(shutil.which("gcc"), "gcc not installed")
class CParserTest(unittest.TestCase):
    def test_c_parser(self):
        out_dir = tempfile.mkdtemp()
        try:
            exe = os.path.join(out_dir, "parse_message")
            subprocess.run(["gcc", "-Wall", "-Werror", "-o", exe,
                            os.path.join(HERE, "parse_message.c")],
                           check=True)
            line = b"F 1532 845123.4 1280 720 2 812 344 60 48 0.83 10 20 30 40 0.61\n"
            res = subprocess.run([exe], input=line, capture_output=True,
                                 check=True)
            self.assertEqual(res.stdout.decode().splitlines(), [
                "seq=1532 t_ms=845123.4 img=1280x720 n=2",
                "bird 0: cx=812 cy=344 w=60 h=48 conf=0.83",
                "bird 1: cx=10 cy=20 w=30 h=40 conf=0.61",
            ])
        finally:
            shutil.rmtree(out_dir)


if __name__ == "__main__":
    unittest.main()
