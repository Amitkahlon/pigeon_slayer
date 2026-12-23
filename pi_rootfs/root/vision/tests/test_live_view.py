"""Tests for live_view.py: the browser view (HTTP, MJPEG)."""
import os
import socket
import sys
import time
import unittest
import urllib.error
import urllib.request

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from live_view import LiveView  # noqa: E402


def jpeg(value):
    ok, buf = cv2.imencode(".jpg", np.full((48, 64, 3), value, np.uint8))
    assert ok
    return buf.tobytes()


class LiveViewTest(unittest.TestCase):
    def setUp(self):
        self.view = LiveView(port=0)        # 0: any free port
        self.view.start()
        self.base = "http://127.0.0.1:%d" % self.view.port

    def tearDown(self):
        self.view.stop()

    def get(self, path):
        return urllib.request.urlopen(self.base + path, timeout=5)

    def status(self, path):
        try:
            return self.get(path).status
        except urllib.error.HTTPError as e:
            return e.code

    def open_stream(self):
        s = socket.create_connection(("127.0.0.1", self.view.port), timeout=5)
        s.sendall(b"GET /stream HTTP/1.1\r\nHost: x\r\n\r\n")
        return s

    def read_until(self, s, count, marker=b"--frame"):
        data = b""
        deadline = time.time() + 5
        while data.count(marker) < count and time.time() < deadline:
            chunk = s.recv(65536)
            if not chunk:
                break
            data += chunk
        return data

    def test_snapshot_before_update(self):
        self.assertEqual(self.status("/snapshot.jpg"), 503)

    def test_snapshot(self):
        jpg = jpeg(10)
        self.view.update(jpg)
        res = self.get("/snapshot.jpg")
        self.assertEqual(res.headers["Content-Type"], "image/jpeg")
        self.assertEqual(res.read(), jpg)

    def test_index(self):
        self.assertIn('<img src="/stream">', self.get("/").read().decode())

    def test_404(self):
        self.assertEqual(self.status("/nope"), 404)

    def test_stream_parts(self):
        s = self.open_stream()
        head = self.read_until(s, 1, b"\r\n\r\n")
        self.assertIn(b"multipart/x-mixed-replace; boundary=frame", head)
        self.view.update(jpeg(20))
        time.sleep(0.1)
        self.view.update(jpeg(30))
        data = head + self.read_until(s, 2)
        self.assertGreaterEqual(data.count(b"--frame"), 2)
        self.assertIn(jpeg(30), data)
        s.close()

    def test_stream_starts_with_latest(self):
        # a new viewer sees the newest picture at once, without waiting
        jpg = jpeg(60)
        self.view.update(jpg)
        s = self.open_stream()
        self.assertIn(jpg, self.read_until(s, 1, jpg))
        s.close()

    def test_viewer_disconnects(self):
        s = self.open_stream()
        self.view.update(jpeg(40))
        self.read_until(s, 1)
        s.close()                           # the browser tab is closed
        for v in range(5):
            self.view.update(jpeg(50 + v))
            time.sleep(0.02)
        self.assertEqual(self.status("/snapshot.jpg"), 200)
        self.assertTrue(self.view.running)

    def test_update_without_viewers_is_fast(self):
        t = time.time()
        for v in range(100):
            self.view.update(jpeg(v))
        self.assertLess(time.time() - t, 1.0)


if __name__ == "__main__":
    unittest.main()
