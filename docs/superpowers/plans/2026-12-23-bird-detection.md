# Bird Detection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Python program on the Pi that reads live camera video, finds birds with a pretrained NanoDet model, sends their positions to a future C app over a Unix datagram socket, and shows an annotated live view in the browser.

**Architecture:** Small focused modules in `pi_rootfs/root/vision/`: model (pre/post-processing), protocol (message format + socket), camera (libcamera capture thread, newest-frame slot), live view (HTTP MJPEG), and `bird_detector.py` wiring them together. OpenCV dnn runs the ONNX model; the Buildroot image gains OpenCV, numpy and the libcamera Python bindings.

**Tech Stack:** Python 3, OpenCV 4.13 (`dnn`, `imgproc`, `imgcodecs`, Python bindings), numpy, libcamera Python bindings (Raspberry Pi fork, `libcamera-rpi`), stdlib `unittest`, `http.server`, `socket`, `threading`. Buildroot 2026.08 with the `buildroot/` external tree.

**Spec:** `docs/superpowers/specs/2026-12-23-bird-detection-design.md`

## Global Constraints

- Code lives in `pi_rootfs/root/vision/` (deployed with `./deploy.sh`, and in the image as `/root/vision/`).
- Tests use stdlib `unittest` only (no pytest on the Pi): run with `python3 -m unittest discover -s tests -v` from `pi_rootfs/root/vision/`. They must pass both on the PC (venv) and on the Pi.
- PC test venv: `python3 -m venv ~/.venvs/pigeon && ~/.venvs/pigeon/bin/pip install numpy opencv-python-headless`.
- Model: NanoDet-Plus-m 416×416, `object_detection_nanodet_2022nov.onnx` (OpenCV zoo, Apache-2.0), stored at `pi_rootfs/root/vision/models/`. COCO class index of "bird" = **14**. Only that class is ever reported.
- Fallback model: YOLOX-s, `object_detection_yolox_2022nov.onnx`, 640×640, chosen with `--kind yolox --model <file>`.
- Default confidence threshold `--conf 0.5`. Live view port `--port 8080`.
- Socket: Unix **datagram**, path `/tmp/pigeon_vision.sock`. The receiver binds it; the detector only sends, and drops the message silently when nobody is bound.
- Message (one datagram per processed frame, also when `n = 0`), ASCII:
  `F <seq> <t_ms> <img_w> <img_h> <n>[ <cx> <cy> <w> <h> <conf>]...\n`
  `t_ms` = capture time on `CLOCK_MONOTONIC` in ms with 1 decimal; `cx cy w h` integer pixels of the `img_w × img_h` frame; `conf` 2 decimals; birds sorted by confidence, highest first.
- Camera stream about 1280×720, BGR layout usable by OpenCV directly. Always process the **newest** frame; never queue frames.
- Targets: ≥ 5 processed fps; end-to-end latency (now − capture time) ≤ 600 ms.
- Stats logged once a second: fps, model ms, latency ms, bird count.
- Commits only after Amit has approved committing (the repo has no commits yet); each task's commit step assumes that approval.

## Review Focus

- The C app (receiver) restarts while the detector runs: sending keeps working, no exception, delivery resumes after it binds again. → test in Task 3.
- A browser tab with the live stream is closed mid-stream: the detector and the server keep running; `/snapshot.jpg` still answers. → test in Task 5.
- The camera is in use (`cam` running) or not detected: the detector exits with a one-line error naming the cause, not a traceback. → manual check in Task 6.
- A photo whose shape differs from the model's (portrait, or small): letterboxing still finds the bird, and boxes map back into the photo. → test in Task 2.
- A bird at the frame edge: returned boxes stay inside the frame (`0 ≤ cx-w/2`, `cx+w/2 ≤ img_w`, same for y). → test in Task 2.

---

### Task 1: Libraries on the Pi (Buildroot) and model check

**Files:**
- Modify: `buildroot/configs/pigeon_slayer_rpi5_defconfig`
- Create: `pi_rootfs/root/vision/models/object_detection_nanodet_2022nov.onnx`, `pi_rootfs/root/vision/models/SOURCES.md`

**Interfaces:**
- Produces: on the Pi, `python3 -c "import cv2, numpy, libcamera"` works; `cv2.__version__` starts with `4.13`.

- [ ] **Step 1: Add to the defconfig:** `BR2_PACKAGE_LIBCAMERA_RPI_PYTHON=y`, `BR2_PACKAGE_OPENCV4=y`, `BR2_PACKAGE_OPENCV4_LIB_DNN=y`, `BR2_PACKAGE_OPENCV4_LIB_IMGPROC=y`, `BR2_PACKAGE_OPENCV4_LIB_IMGCODECS=y`, `BR2_PACKAGE_OPENCV4_LIB_PYTHON=y`, `BR2_PACKAGE_OPENCV4_WITH_JPEG=y`. Turn off every other `BR2_PACKAGE_OPENCV4_LIB_*` that defaults to `y`.
- [ ] **Step 2: Load and check it:** in `buildroot-2026.08`, `make pigeon_slayer_rpi5_defconfig`, then confirm each line from Step 1 is in `.config` (Buildroot drops unknown symbols silently).
- [ ] **Step 3: Build:** `BR2_DL_DIR=../rpi-buildroot-2026.08/dl make opencv4 libcamera-rpi-dirclean libcamera-rpi`, then `make` (so the target dir is complete). Expected: exit 0; `output/target/usr/lib/python3*/site-packages/cv2` and `.../libcamera` exist. Add the new checksums to hash files only if Buildroot asks.
- [ ] **Step 4: Copy to the Pi over SSH:** tar from `output/target`: `usr/lib/python3*/site-packages/{cv2,numpy,libcamera}`, `usr/lib/libopencv_*`, `usr/lib/libprotobuf*`, the rebuilt libcamera files (`usr/lib/libcamera*`, `usr/lib/libcamera/`, `usr/libexec/libcamera/`, `usr/share/libcamera/`) and any other new library numpy/OpenCV link against (check with `readelf -d` on `cv2*.so`). The Pi's BusyBox tar has no `-z`.
- [ ] **Step 5: Verify on the Pi:** `python3 -c "import cv2, numpy, libcamera; print(cv2.__version__, numpy.__version__)"` prints `4.13…`; `cam -l` still lists the imx415.
- [ ] **Step 6: Fetch the model** from `https://huggingface.co/opencv/object_detection_nanodet/resolve/main/object_detection_nanodet_2022nov.onnx` (3,800,954 bytes) into `models/`; write `models/SOURCES.md` with URL, licence (Apache-2.0) and sha256.
- [ ] **Step 7: Model loads on the Pi:** deploy, then `python3 -c "import cv2; n=cv2.dnn.readNet('/root/vision/models/object_detection_nanodet_2022nov.onnx'); print('ok')"` prints `ok`. If it fails, stop and report: this is the spec's import risk.
- [ ] **Step 8: Commit** defconfig and `models/`.

### Task 2: Model wrapper (`bird_model.py`)

**Files:**
- Create: `pi_rootfs/root/vision/bird_model.py`, `pi_rootfs/root/vision/tests/test_bird_model.py`, `pi_rootfs/root/vision/tests/data/` (`pigeon.jpg`, `people.jpg`, `SOURCES.md`)

**Interfaces:**
- Consumes: the model file from Task 1.
- Produces:
  - `Detection(NamedTuple)`: `cx: int, cy: int, w: int, h: int, conf: float`
  - `BirdModel(model_path: str, kind: str = "nanodet", conf: float = 0.5, threads: int = 3)`; `kind` in `{"nanodet", "yolox"}`, otherwise `ValueError`.
  - `BirdModel.detect(frame_bgr: numpy.ndarray) -> list[Detection]`: birds only, `conf >= self.conf`, highest first, boxes clamped to the frame.
  - `BirdModel.input_size: tuple[int, int]` (`(416, 416)` for nanodet).

- [ ] **Step 1: Test photos:** from Wikimedia Commons, one photo with one clearly visible pigeon (`pigeon.jpg`) and one with people and no birds (`people.jpg`), each scaled to at most 1280 px wide. Record URL, author and licence in `tests/data/SOURCES.md`.
- [ ] **Step 2: Write the failing tests** (`setUpClass` loads one `BirdModel` with the nanodet file and `conf=0.5`):
  - `test_finds_pigeon`: `detect(pigeon)` returns ≥ 1 detection and `dets[0].conf > 0.65`.
  - `test_ignores_people`: `detect(people) == []`.
  - `test_sorted_by_conf`: confidences are non-increasing.
  - `test_portrait_photo`: `numpy.rot90(pigeon)` (made contiguous) still gives ≥ 1 detection with `conf > 0.65`.
  - `test_boxes_inside_frame`: pigeon pasted at the right edge of a 1280×720 grey canvas (its right side cut off): for every detection `cx - w//2 >= 0`, `cx + (w+1)//2 <= 1280`, same for y with 720.
  - `test_unknown_kind`: `BirdModel(path, kind="ssd")` raises `ValueError`.
- [ ] **Step 3: Run the tests (PC venv), expect failure:** `ImportError: bird_model`.
- [ ] **Step 4: Implement `bird_model.py`.** Port pre- and post-processing from the OpenCV zoo's `models/object_detection_nanodet/nanodet.py` (letterbox, mean/std, distribution-based box decode, strides) and `models/object_detection_yolox/yolox.py`, with an Apache-2.0 attribution comment. Use `cv2.dnn.NMSBoxes` for non-maximum suppression and `cv2.setNumThreads(threads)`. Keep only class 14. Map boxes back through the letterbox scale and padding, then clamp to the frame.
- [ ] **Step 5: Run the tests on the PC, expect PASS.**
- [ ] **Step 6: Deploy and run the tests on the Pi** (`cd /root/vision && python3 -m unittest discover -s tests -v`), expect PASS; note how long one `detect` takes (printed by a one-off `timeit` call).
- [ ] **Step 7: Commit.**

### Task 3: Message format and socket (`vision_protocol.py`, `vision_listener.py`)

**Files:**
- Create: `pi_rootfs/root/vision/vision_protocol.py`, `pi_rootfs/root/vision/vision_listener.py`, `pi_rootfs/root/vision/tests/test_vision_protocol.py`, `pi_rootfs/root/vision/tests/parse_message.c`

**Interfaces:**
- Consumes: `Detection` from Task 2.
- Produces:
  - `SOCKET_PATH = "/tmp/pigeon_vision.sock"`
  - `format_message(seq: int, t_ms: float, img_w: int, img_h: int, dets: list[Detection]) -> bytes`
  - `parse_message(data: bytes) -> tuple[int, float, int, int, list[Detection]]` (`ValueError` on a malformed line)
  - `Publisher(path: str = SOCKET_PATH)` with `send(data: bytes) -> bool` (True if delivered; never raises when no receiver is bound) and `close()`
  - `vision_listener.py [--path P]`: binds the path (removes a stale file first), prints each message, removes the file on exit.

- [ ] **Step 1: Write the failing tests:**
  - `test_format_example`: `format_message(1532, 845123.4, 1280, 720, [Detection(812, 344, 60, 48, 0.83)]) == b"F 1532 845123.4 1280 720 1 812 344 60 48 0.83\n"`
  - `test_format_no_bird`: `format_message(7, 10.0, 1280, 720, []) == b"F 7 10.0 1280 720 0\n"`
  - `test_round_trip`: two detections → `parse_message(format_message(...))` gives back the same values.
  - `test_parse_rejects_garbage`: `parse_message(b"hello\n")` raises `ValueError`.
  - `test_send_without_receiver`: `Publisher(tmp_path).send(b"x\n")` returns `False`, no exception.
  - `test_receiver_restarts`: bind a receiver at a temp path, send → received; close and unlink the receiver, send → `False`; bind again, send → received.
  - `test_c_parser` (skipped if `gcc` is missing): compile `tests/parse_message.c` (reads one line with `sscanf("F %d %lf %d %d %d", ...)` then `n` groups of `%d %d %d %d %lf`, prints them as `seq=… n=… cx=…`), feed it the example line, check its output.
- [ ] **Step 2: Run, expect failure** (`ImportError`).
- [ ] **Step 3: Implement** `vision_protocol.py` (`socket.AF_UNIX, SOCK_DGRAM`, `sendto`, catch `FileNotFoundError`/`ConnectionRefusedError`), then `vision_listener.py`.
- [ ] **Step 4: Run the tests, expect PASS** (PC and Pi).
- [ ] **Step 5: Commit.**

### Task 4: Photo mode and drawing (`bird_view.py`, `bird_detector.py --image`)

**Files:**
- Create: `pi_rootfs/root/vision/bird_view.py`, `pi_rootfs/root/vision/bird_detector.py`, `pi_rootfs/root/vision/tests/test_image_mode.py`

**Interfaces:**
- Consumes: `BirdModel`, `Detection` (Task 2).
- Produces:
  - `annotate(frame_bgr, dets: list[Detection], stats: dict | None = None) -> numpy.ndarray`: a copy with a box and confidence per bird and, if given, `stats` keys `fps`, `model_ms`, `latency_ms` as text.
  - `bird_detector.py` CLI (argparse): `--image PATH`, `--conf 0.5`, `--port 8080`, `--model models/object_detection_nanodet_2022nov.onnx` (relative to the script), `--kind nanodet`, `--no-view`.
  - `run_image(path: str, model: BirdModel) -> list[Detection]`: prints one line per bird (`bird cx=812 cy=344 w=60 h=48 conf=0.83`, or `no birds`), writes `<stem>_detected.jpg` next to the photo.

- [ ] **Step 1: Write the failing tests:**
  - `test_annotate_copies`: `annotate(img, [Detection(...)])` has the input's shape and differs from it; the input is unchanged.
  - `test_run_image_pigeon`: on a temp copy of `pigeon.jpg`, returns ≥ 1 detection and `pigeon_detected.jpg` exists.
  - `test_cli_people`: `subprocess.run([sys.executable, "bird_detector.py", "--image", people_copy])` exits 0 and prints `no birds`.
  - `test_cli_missing_file`: `--image /nonexistent.jpg` exits non-zero with a one-line message containing `cannot read`, and no `Traceback` in stderr.
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement** `bird_view.py` and `bird_detector.py` with the `--image` path only (camera mode comes in Task 6; without `--image` it prints `camera mode: not implemented yet` for now).
- [ ] **Step 4: Run the tests, expect PASS** (PC and Pi).
- [ ] **Step 5: Commit.**

### Task 5: Live view server (`live_view.py`)

**Files:**
- Create: `pi_rootfs/root/vision/live_view.py`, `pi_rootfs/root/vision/tests/test_live_view.py`

**Interfaces:**
- Produces: `LiveView(port: int = 8080)` with `start()` (background thread, `ThreadingHTTPServer`), `update(jpeg: bytes)`, `stop()`. Routes: `/` HTML page containing `<img src="/stream">`; `/stream` `multipart/x-mixed-replace; boundary=frame`, one part per `update`; `/snapshot.jpg` the latest JPEG (`503` before the first update); anything else `404`.

- [ ] **Step 1: Write the failing tests** (port 0 or a free port from the OS; tiny JPEG made with `cv2.imencode`):
  - `test_snapshot_before_update`: `/snapshot.jpg` → 503.
  - `test_snapshot`: after `update(jpg)`, `/snapshot.jpg` returns exactly `jpg` with `Content-Type: image/jpeg`.
  - `test_index`: `/` contains `<img src="/stream">`.
  - `test_404`: `/nope` → 404.
  - `test_stream_parts`: read `/stream` over a raw socket, call `update` twice, see two `--frame` parts.
  - `test_viewer_disconnects`: open `/stream`, close the socket mid-stream, call `update` a few more times; `/snapshot.jpg` still returns 200 and no exception escaped (thread still alive).
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement** (a `threading.Condition` to wake stream handlers on `update`; catch `BrokenPipeError`/`ConnectionResetError` in the stream handler).
- [ ] **Step 4: Run the tests, expect PASS** (PC and Pi).
- [ ] **Step 5: Commit.**

### Task 6: Camera capture and the live detector (`camera.py`, `bird_detector.py` camera mode)

**Files:**
- Create: `pi_rootfs/root/vision/camera.py`, `pi_rootfs/root/vision/tests/test_latest_slot.py`, `pi_rootfs/root/vision/check_camera.py`
- Modify: `pi_rootfs/root/vision/bird_detector.py`

**Interfaces:**
- Consumes: Tasks 2–5.
- Produces:
  - `Frame(NamedTuple)`: `seq: int, t_ms: float, image: numpy.ndarray`
  - `LatestSlot` with `put(item)` (replaces any unread item), `get(timeout: float) -> item | None` (waits for a newer item than the last one returned).
  - `CameraError(Exception)` with a one-line human message.
  - `Camera(width: int = 1280, height: int = 720)` with `start()`, `latest(timeout: float = 1.0) -> Frame | None`, `stop()`. `start()` raises `CameraError("no camera found")` or `CameraError("camera busy (is cam running?)")`.

- [ ] **Step 1: Write the failing tests** for `LatestSlot` (pure Python, run on PC):
  - `test_newest_wins`: put 1, 2, 3 then `get` → 3.
  - `test_get_waits_for_new`: after `get` → 3, `get(timeout=0.05)` → `None`; put 4 from another thread → `get` returns 4.
- [ ] **Step 2: Run, expect failure; implement `LatestSlot`; run, expect PASS.**
- [ ] **Step 3: Implement `Camera`** with the libcamera Python bindings: one viewfinder stream at `width × height`, pixel format giving BGR byte order for OpenCV, buffers mmap'ed into numpy (copy before re-queuing the request), `seq` counted by us, `t_ms` from the request metadata's sensor timestamp (ns → ms). Map the acquire failure to `CameraError("camera busy (is cam running?)")` and an empty camera list to `CameraError("no camera found")`.
- [ ] **Step 4: Write `check_camera.py`** (Pi only): grab 30 frames, print shape, fps, and for each frame `age = clock_gettime(CLOCK_MONOTONIC)*1000 - t_ms`. Expected on the Pi: shape `(720, 1280, 3)`, `seq` strictly increasing, `t_ms` increasing, every `age` between 0 and 200 ms (proves the clock is `CLOCK_MONOTONIC`). Save one frame as `/tmp/check.jpg` and look at it: upright, normal colours (red not swapped with blue).
- [ ] **Step 5: Camera mode in `bird_detector.py`:** start `Camera`, `LiveView` (unless `--no-view`), `Publisher`; loop: `frame = camera.latest()`, `dets = model.detect(frame.image)`, `publisher.send(format_message(frame.seq, frame.t_ms, w, h, dets))`, `view.update(jpeg of annotate(...))` scaled to 640 px wide; once a second print `fps 6.1  model 142 ms  latency 231 ms  birds 1`. `CameraError` → print `error: <message>` and exit 1. Ctrl+C → stop everything cleanly.
- [ ] **Step 6: Verify on the Pi:**
  - `./bird_detector.py` + `./vision_listener.py` in a second SSH session: one line per frame, `n = 0` lines with no bird.
  - Browser at `http://10.10.0.17:8080/`: live video; a pigeon photo on a phone in front of the camera gets a box with conf > 0.65; a hand or face gets none.
  - The stats line shows fps ≥ 5 and latency ≤ 600 ms. If not, report the numbers; do not change the model without Amit.
  - With `cam` capturing in another session, `./bird_detector.py` prints `error: camera busy (is cam running?)` and exits 1.
- [ ] **Step 7: Run the whole test suite on the Pi, expect PASS. Commit.**

### Task 7: Docs and the image

**Files:**
- Create: `pi_rootfs/root/vision/README.md`
- Modify: `README.md` (folder table), `pi_rootfs/root/pantilt/pantilt_config.json`

- [ ] **Step 1: `vision/README.md`:** how to run (both modes, every option), the message format exactly as in Global Constraints with the example line and a C `sscanf` snippet (from `tests/parse_message.c`), the live view URL, how to run the tests, how to switch to YOLOX.
- [ ] **Step 2: Root `README.md`:** add `pi_rootfs/root/vision/` to the folder table.
- [ ] **Step 3: Save the calibration:** `scp -O root@10.10.0.17:/root/pantilt/pantilt_config.json pi_rootfs/root/pantilt/`.
- [ ] **Step 4: Build the image:** in `buildroot-2026.08`, `BR2_DL_DIR=../rpi-buildroot-2026.08/dl make`; expect exit 0 and `/root/vision/` with the model in `output/target`. Flashing is Amit's step (it wipes the card).
- [ ] **Step 5: Commit.**
