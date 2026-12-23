"""Live view in the browser: http://<pi>:8080/

    view = LiveView(port=8080)
    view.start()                  # web server in background threads
    view.update(jpeg_bytes)       # newest picture, call once per frame
    view.stop()

Routes: /  (page with the video), /stream  (MJPEG: one JPEG part per
update), /snapshot.jpg  (latest picture; 503 before the first one).
A viewer that disconnects only ends its own thread; update() never waits
for viewers.
"""
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = b"""<!DOCTYPE html>
<html><head><title>Pigeon Slayer</title>
<style>body{background:#111;color:#ddd;font-family:sans-serif;margin:0;
text-align:center}img{max-width:100%;height:auto}</style></head>
<body><h3>Pigeon Slayer: live bird detection</h3>
<img src="/stream"></body></html>
"""


class LiveView:
    def __init__(self, port=8080):
        self._jpeg = None
        self._count = 0                   # number of updates so far
        self._cond = threading.Condition()
        self._running = False
        view = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):      # keep the terminal quiet
                pass

            def do_GET(self):
                if self.path == "/":
                    self._send(200, "text/html", PAGE)
                elif self.path == "/snapshot.jpg":
                    jpeg = view._jpeg
                    if jpeg is None:
                        self._send(503, "text/plain", b"no picture yet\n")
                    else:
                        self._send(200, "image/jpeg", jpeg)
                elif self.path == "/stream":
                    self._stream()
                else:
                    self._send(404, "text/plain", b"not found\n")

            def _send(self, code, ctype, body):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _stream(self):
                # decided before the headers go out, so no update is missed;
                # a picture that already exists is sent at once
                with view._cond:
                    seen = view._count - 1 if view._jpeg is not None else 0
                self.send_response(200)
                self.send_header("Content-Type",
                                 "multipart/x-mixed-replace; boundary=frame")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                try:
                    while view._running:
                        with view._cond:
                            view._cond.wait_for(
                                lambda: view._count != seen
                                or not view._running, timeout=1.0)
                            if view._count == seen:
                                continue
                            seen, jpeg = view._count, view._jpeg
                        self.wfile.write(
                            b"--frame\r\nContent-Type: image/jpeg\r\n"
                            b"Content-Length: %d\r\n\r\n" % len(jpeg)
                            + jpeg + b"\r\n")
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass                       # the viewer went away

        self._server = ThreadingHTTPServer(("", port), Handler)
        self._server.daemon_threads = True
        self.port = self._server.server_address[1]
        self._thread = None

    @property
    def running(self):
        return self._running and self._thread is not None \
            and self._thread.is_alive()

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        name="live-view", daemon=True)
        self._thread.start()

    def update(self, jpeg):
        with self._cond:
            self._jpeg = jpeg
            self._count += 1
            self._cond.notify_all()

    def stop(self):
        self._running = False
        with self._cond:
            self._cond.notify_all()
        self._server.shutdown()
        self._server.server_close()
