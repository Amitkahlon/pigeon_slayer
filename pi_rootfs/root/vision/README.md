# Bird detection (vision)

Finds birds in the live camera picture, sends their positions to the C
control app, and shows a live view in the browser.

| File | What it is |
|---|---|
| `bird_detector.py` | The program: camera mode (default) or `--image` photo mode |
| `bird_model.py` | The AI model: picture in, list of birds out |
| `camera.py` | Live frames from libcamera, newest frame only |
| `vision_protocol.py` | The message format and the socket to the C app |
| `live_view.py` | The browser view (MJPEG over HTTP) |
| `bird_view.py` | Draws boxes and stats on a picture |
| `vision_listener.py` | Prints the messages: a stand-in for the C app |
| `check_camera.py` | Camera check: size, fps, timestamp clock |
| `models/` | The model files (see `models/SOURCES.md`) |
| `tests/` | Tests and test photos |

## Run it (on the Pi)

    cd /root/vision
    ./bird_detector.py                     # camera + live view + messages
    ./bird_detector.py --image photo.jpg   # birds in a photo -> photo_detected.jpg

Then open `http://10.10.0.17:8080/` in the PC's browser to watch.
Once a second it prints `fps 10.9  model 87 ms  latency 125 ms  birds 0`:
latency is the time from the camera taking the picture to the message
being sent (the PDR asks for at most 600 ms).

| Option | Default | Meaning |
|---|---|---|
| `--conf` | 0.5 | lowest confidence reported (0..1) |
| `--port` | 8080 | live view port |
| `--no-view` | off | no live view (saves a little CPU) |
| `--model` | `models/object_detection_nanodet_2022nov.onnx` | model file |
| `--kind` | `nanodet` | `nanodet` or `yolox` |

Only one program can use the camera: stop `cam` first, or you get
`error: camera busy (is cam running?)`.

## Messages to the C app

A Unix **datagram** socket at `/tmp/pigeon_vision.sock`. The **C app binds**
it; the detector sends to it, and drops messages while nobody is listening,
so either side can start or restart first. One line per processed frame,
also when there is no bird:

    F <seq> <t_ms> <img_w> <img_h> <n>[ <cx> <cy> <w> <h> <conf>]...

    F 1532 845123.4 1280 720 1 812 344 60 48 0.83

| Field | Meaning |
|---|---|
| `seq` | frame number (gaps are normal: old frames are skipped) |
| `t_ms` | capture time, `CLOCK_MONOTONIC`, milliseconds |
| `img_w img_h` | picture size the coordinates refer to (1280 720) |
| `n` | number of birds, then per bird: |
| `cx cy` | box centre, pixels (0,0 = top left) |
| `w h` | box size, pixels |
| `conf` | confidence 0.00-1.00, best bird first |

In C (full example: `tests/parse_message.c`):

    int seq, w, h, n, pos;
    double t_ms;
    sscanf(line, "F %d %lf %d %d %d%n", &seq, &t_ms, &w, &h, &n, &pos);
    /* then n times: sscanf(line + pos, " %d %d %d %d %lf%n", ...) */

Age of a detection in C: `now_ms - t_ms`, with `now_ms` from
`clock_gettime(CLOCK_MONOTONIC, ...)`.

To watch the messages without the C app: `./vision_listener.py` in a
second terminal.

## Models

| Model | Time per frame (Pi 5) | Confidence on the test pigeon |
|---|---|---|
| NanoDet-Plus-m 416 (default) | ~85 ms (~11 fps live) | 0.70 |
| YOLOX-s 640 | ~525 ms (~2 fps) | 0.94 |

YOLOX is more sure but too slow for the 600 ms budget. To try it, download
`object_detection_yolox_2022nov.onnx` from
https://huggingface.co/opencv/object_detection_yolox into `models/` and run
`./bird_detector.py --kind yolox --model models/object_detection_yolox_2022nov.onnx`.

## Tests

On the Pi: `cd /root/vision && python3 -m unittest discover -s tests -v`
On the PC (venv with numpy and `opencv-python-headless<5`):
`~/.venvs/pigeon/bin/python -m unittest discover -s tests -v` from this folder.
The C parser test needs `gcc` (skipped on the Pi).
