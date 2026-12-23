# Bird detection (vision) – design

Date: 2026-12-23 · Project deadline: 2027-01-04

## Intent

Pigeon Slayer drives birds off a balcony with a water squirt aimed by a
camera on a pan-tilt (see `docs/Project-Proposal-Amit-Kahlon.docx`, `docs/PDR.pptx`).
This piece is **FR-01, real-time bird detection**: the camera streams live
video, and a Python program finds birds in each frame and reports **where
they are**. A later C control app (state machine, aiming, pump, kernel driver)
uses those positions. The bootcamp expects C for the system; Python is fine
for the recognition.

## Goals

- Live frames from the Arducam IMX415, processed continuously.
- Detect **birds** (and only birds) with a pretrained model; for each one,
  report a box (centre x/y, width, height in pixels) and a confidence score.
- Fast enough for the PDR: detection ≤ 600 ms end-to-end (NFR-01);
  aim for ≥ 5 processed frames per second.
- Send the detections to the future C app over a local socket, in a format
  simple to parse in C.
- A live view in the PC's browser (boxes, confidence, fps, latency drawn on the
  video), so detection can be checked by eye while developing.
- A file mode: run detection on a photo, so the model can be tested without
  waiting for a real pigeon.

## Non-goals (this piece)

- Moving the pan-tilt, tracking, aiming, the pump, the kernel driver, the C app.
- The **confirmation rule** (confidence > 0.65 over 2–3 consecutive frames,
  PDR FR-06): it belongs in the C app's IDLE state, per the PDR. The
  detector reports every bird above a lower threshold, each frame.
- Recording video files / highlight clips (FR-09), a remote server (FR-08
  beyond the LAN browser view), starting automatically at boot.
- Training a model, or telling pigeons from other birds (the model's class is
  "bird").

## Anti-goals (failure even if it "works")

- Reporting people, cats or moving leaves as birds: the system would end up
  spraying people. Only the model's "bird" class is ever reported.
- Latency that grows over time: frames must never queue up. The detector
  always works on the **newest** frame and drops older ones.
- The live view slowing detection down: it is a side output; if needed it is
  updated less often than detection runs.

## Constraints

- Raspberry Pi 5 CPU only (no AI accelerator). Buildroot 2026.08 image built
  from `buildroot/` (external tree); 512 MB rootfs, 86 MB used today.
- Camera access through libcamera (Raspberry Pi fork, `libcamera-rpi`
  package). The picture is already upright (`rotation=0` in `config.txt`).
- Available in Buildroot: OpenCV 4.13 (with the `dnn` module and Python
  bindings), numpy, python-pybind. Not available: onnxruntime, ncnn,
  TensorFlow Lite Python bindings.
- Only one program can use the camera at a time (`cam` must not be running).

## Approaches considered

1. **Pretrained neural-network detector via OpenCV dnn (chosen).** Knows
   "bird" as a class, gives confidence scores (needed for the PDR's threshold
   rule), no training. Expected ~5–10 fps on the Pi 5 CPU. Weak spot: birds
   that are very small in the frame, because the image is shrunk to the model's
   input size (416×416).
2. Motion detection (OpenCV background subtraction). 30+ fps and simple, but
   cannot tell a bird from a person, cat or leaf and has no confidence score,
   which goes against the PDR goal of telling birds from other animals. Rejected.
3. Motion detection to wake up the neural network. Faster on average, more to
   build and tune. Kept as a later optimisation only if 1 is too slow.

Amit picked approach 1.

## Design

### Software added to the image (Buildroot, `buildroot/configs/pigeon_slayer_rpi5_defconfig`)

- `BR2_PACKAGE_LIBCAMERA_RPI_PYTHON=y`: libcamera Python bindings (`import libcamera`).
- `BR2_PACKAGE_OPENCV4=y` with only the modules needed: core, `imgproc`,
  `imgcodecs` (JPEG), `dnn`, and the Python bindings (`LIB_PYTHON`, which
  pulls in numpy). Other OpenCV modules off, to keep build time and size down.

### Model

- **NanoDet-Plus-m, 416×416**, from the OpenCV model zoo
  (`object_detection_nanodet_2022nov.onnx`, 3.8 MB, Apache-2.0, trained on COCO,
  80 classes; "bird" is class index 14). Pre- and post-processing follow the
  OpenCV zoo's NanoDet demo (letterbox resize, normalisation, box decoding,
  non-maximum suppression).
- Fallback if accuracy is too poor: YOLOX-s from the same zoo
  (`object_detection_yolox_2022nov.onnx`, 35.9 MB, 640×640, more accurate,
  slower). The model file and type are a command-line option, so switching is
  a flag, not a rewrite.
- The model file lives in the repo next to the code.

### Program layout (in `pi_rootfs/root/vision/`, so `deploy.sh` and the image pick it up)

- `bird_detector.py`: the detector. Threads:
  - **capture**: runs libcamera, keeps only the newest frame (plus its
    capture timestamp and a sequence number);
  - **detection** (main loop): takes the newest frame, runs the model, keeps
    "bird" detections at or above `--conf` (default 0.5), sends a message,
    updates the live view and the stats;
  - **web server**: serves the live view.
- `bird_model.py`: model loading, pre-processing and post-processing
  (NanoDet, plus YOLOX for the fallback), so the detector stays readable.
- `vision_listener.py`: prints the socket messages; a stand-in for the C app,
  for testing.
- `README.md`: how to run, the message format, how to test.

### Camera stream

One libcamera stream, about 1280×720 in a BGR pixel layout OpenCV can use
directly. The detector letterboxes it to 416×416 for the model; the live
view uses a scaled-down copy.

### Messages to the C app (the contract)

- Unix **datagram** socket at `/tmp/pigeon_vision.sock`. The **C app binds**
  it (it is the receiver); the detector sends to it. If nothing is listening,
  the detector silently drops the message, so either side can start first or
  restart.
- One datagram per processed frame, **sent even when no bird is found**
  (so the C app knows vision is alive and how fresh the data is). One ASCII line:

      F <seq> <t_ms> <img_w> <img_h> <n>[ <cx> <cy> <w> <h> <conf>]...\n

  - `seq`: frame sequence number; `t_ms`: capture time, `CLOCK_MONOTONIC`, in
    milliseconds (the same clock C's `clock_gettime(CLOCK_MONOTONIC)` uses, so
    the C app can compute the age of a detection);
  - `img_w img_h`: frame size the coordinates refer to;
  - `n`: number of birds, followed by `n` groups: box centre `cx cy`, size
    `w h` (integer pixels), `conf` (0.00–1.00), sorted by confidence, highest first.
  - Example: `F 1532 845123.4 1280 720 1 812 344 60 48 0.83`
- Parseable in C with `sscanf`. Format changes must keep C and Python in step;
  the README documents it.

### Live view

- HTTP on port 8080 of the Pi: `http://10.10.0.17:8080/` shows the video;
  `/stream` is an MJPEG stream; `/snapshot.jpg` is the latest annotated frame.
- Drawn on each frame: a box and confidence per bird, fps, model time,
  end-to-end latency.

### Command line

    ./bird_detector.py                     # camera + live view + socket
    ./bird_detector.py --image bird.jpg    # detect in a photo, print the boxes,
                                           # write bird_detected.jpg
    Options: --conf 0.5  --port 8080  --model <file>  --no-view

### Logs and measurements

Once a second: processed fps, model time (ms), end-to-end latency (now minus
capture time, ms), number of birds. This is how NFR-01 (≤ 600 ms) is checked.

### Getting it onto the Pi

During development, the new libraries (OpenCV, numpy, libcamera Python
bindings) are built with Buildroot and copied over SSH, like libcamera
before; the code goes with `deploy.sh`. At the end, one new image is built
and flashed, after saving the Pi's `pantilt_config.json` into the repo.

## How we know it works

1. `--image` on a few bird photos: each bird found with confidence > 0.65;
   a photo with people and no birds: nothing reported.
2. Live: a bird photo on a phone held in front of the camera shows a box in
   the browser; a hand or a person in front of the camera does not.
3. Stats: ≥ 5 fps and end-to-end latency ≤ 600 ms.
4. `vision_listener.py` prints one well-formed line per frame, with `n=0` lines
   when there is no bird.
5. Best: a real pigeon on the balcony.

## Risks

- **Small, distant birds** may be missed at 416×416. If the real balcony
  distance shows this, options are the larger YOLOX model or cutting the
  frame into tiles. Decide after a real-world test.
- OpenCV 4.13's ONNX importer must load the zoo models: checked first, on
  the PC side if possible, before the rest is built.
- The libcamera Python bindings in the Raspberry Pi fork must build with
  Buildroot's pybind; checked early.
- Outdoor light (backlight, dusk) can lower confidence; tune `--conf` then.

## Left to the builder

Exact stream size and pixel format, thread and queue details, OpenCV thread
count (leave a core free for the future C app), the HTML of the live page,
the stats log format, and how timestamps are read from libcamera's request
metadata (verify the clock is `CLOCK_MONOTONIC`).
