"""Draw detections (and optional stats) on a picture, for the live view and
the --image mode."""
import cv2

GREEN = (0, 220, 0)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)


def _text(img, text, x, y, scale):
    """White text with a black outline, readable on any background."""
    for colour, thick in ((BLACK, 4), (WHITE, 1)):
        cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale,
                    colour, thick, cv2.LINE_AA)


def annotate(frame_bgr, dets, stats=None):
    """A copy of the frame with a box and confidence per bird and, if given,
    stats (keys fps, model_ms, latency_ms) in the top-left corner."""
    out = frame_bgr.copy()
    scale = max(out.shape[1] / 1280, 0.4)     # text size follows the picture
    thick = max(int(round(2 * scale)), 1)
    for d in dets:
        x1, y1 = d.cx - d.w // 2, d.cy - d.h // 2
        cv2.rectangle(out, (x1, y1), (x1 + d.w, y1 + d.h), GREEN, thick + 1)
        _text(out, "bird %.2f" % d.conf, x1, max(y1 - int(8 * scale), 15),
              0.8 * scale)
    if stats:
        _text(out, "%.1f fps  model %d ms  latency %d ms"
              % (stats["fps"], stats["model_ms"], stats["latency_ms"]),
              int(10 * scale), int(35 * scale), 0.9 * scale)
    return out
