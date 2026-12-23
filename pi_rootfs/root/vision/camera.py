"""Live frames from the camera (libcamera Python bindings).

    cam = Camera(1280, 720)
    cam.start()                   # CameraError if missing or busy
    frame = cam.latest()          # newest Frame, or None after 1 s
    cam.stop()

A background thread keeps only the newest frame: a slow reader skips old
frames instead of falling behind (no queue builds up).
"""
import mmap
import selectors
import threading
from typing import NamedTuple

import numpy as np


class Frame(NamedTuple):
    seq: int              # our frame counter, from 0
    t_ms: float           # capture time, CLOCK_MONOTONIC, milliseconds
    image: np.ndarray     # height x width x 3, BGR (OpenCV order)


class CameraError(Exception):
    """A camera problem, as a one-line message for the user."""


class LatestSlot:
    """Holds one item; put() replaces it, get() waits for a newer one."""

    def __init__(self):
        self._cond = threading.Condition()
        self._item = None
        self._count = 0        # items put so far
        self._taken = 0        # count when get() last returned

    def put(self, item):
        with self._cond:
            self._item = item
            self._count += 1
            self._cond.notify_all()

    def get(self, timeout):
        """The newest item not returned yet, or None after timeout seconds."""
        with self._cond:
            if not self._cond.wait_for(lambda: self._count != self._taken,
                                       timeout):
                return None
            self._taken = self._count
            return self._item


class Camera:
    def __init__(self, width=1280, height=720):
        self.width, self.height = width, height
        self._slot = LatestSlot()
        self._running = False
        self._thread = None
        self._cam = None

    def start(self):
        import libcamera                # only on the Pi
        self._lc = libcamera
        self._cm = libcamera.CameraManager.singleton()
        if not self._cm.cameras:
            raise CameraError("no camera found")
        cam = self._cm.cameras[0]
        try:
            cam.acquire()
        except Exception:
            raise CameraError("camera busy (is cam running?)")
        self._cam = cam
        try:
            self._configure()
        except Exception:
            self._release()
            raise

    def _configure(self):
        lc, cam = self._lc, self._cam
        config = cam.generate_configuration([lc.StreamRole.Viewfinder])
        sc = config.at(0)
        sc.size = lc.Size(self.width, self.height)
        # libcamera's RGB888 is stored as B, G, R bytes: OpenCV's order
        sc.pixel_format = lc.PixelFormat("RGB888")
        config.validate()
        if str(sc.pixel_format) != "RGB888":
            raise CameraError("camera cannot give RGB888 (got %s)"
                              % sc.pixel_format)
        cam.configure(config)
        self.width, self.height = sc.size.width, sc.size.height
        self._stride = sc.stride
        self._stream = sc.stream

        self._allocator = lc.FrameBufferAllocator(cam)
        if self._allocator.allocate(self._stream) <= 0:
            raise CameraError("cannot allocate camera buffers")
        self._maps = {}                  # buffer -> mmap of its plane
        self._requests = []
        for i, fb in enumerate(self._allocator.buffers(self._stream)):
            plane = fb.planes[0]
            self._maps[i] = (mmap.mmap(plane.fd, plane.offset + plane.length,
                                       mmap.MAP_SHARED, mmap.PROT_READ),
                             plane.offset)
            req = cam.create_request(i)
            req.add_buffer(self._stream, fb)
            self._requests.append(req)

        cam.start()
        for req in self._requests:
            cam.queue_request(req)
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="camera",
                                        daemon=True)
        self._thread.start()

    def _loop(self):
        seq = 0
        sel = selectors.DefaultSelector()
        sel.register(self._cm.event_fd, selectors.EVENT_READ)
        complete = self._lc.Request.Status.Complete
        while self._running:
            if not sel.select(timeout=0.5):
                continue
            for req in self._cm.get_ready_requests():
                if req.status == complete and self._running:
                    fb = req.buffers[self._stream]
                    self._slot.put(Frame(seq, fb.metadata.timestamp / 1e6,
                                         self._copy(req.cookie)))
                    seq += 1
                if self._running:
                    req.reuse()
                    self._cam.queue_request(req)
        sel.close()

    def _copy(self, index):
        """The buffer's picture as a (height, width, 3) array, row padding
        (stride) removed; copied, because the buffer is reused."""
        buf, offset = self._maps[index]
        rows = np.frombuffer(buf, np.uint8, self._stride * self.height,
                             offset).reshape(self.height, self._stride)
        return rows[:, :self.width * 3].reshape(
            self.height, self.width, 3).copy()

    def latest(self, timeout=1.0):
        return self._slot.get(timeout)

    def stop(self):
        if self._running:
            self._running = False
            self._thread.join(timeout=2)
            self._cam.stop()
        self._release()

    def _release(self):
        for buf, _ in getattr(self, "_maps", {}).values():
            buf.close()
        self._maps = {}
        if self._cam is not None:
            self._cam.release()
            self._cam = None
