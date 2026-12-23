"""Find birds in a picture with a pretrained detection model (OpenCV dnn).

    model = BirdModel("models/object_detection_nanodet_2022nov.onnx")
    for d in model.detect(frame_bgr):          # birds only, best first
        print(d.cx, d.cy, d.w, d.h, d.conf)    # box centre and size, pixels

Two model types, both from the OpenCV model zoo (Apache-2.0); the pre- and
post-processing below is ported from the zoo's nanodet.py / yolox.py and
their demo.py (https://github.com/opencv/opencv_zoo):
  nanodet: NanoDet-Plus-m, 416x416, small and fast (the default)
  yolox:   YOLOX-s, 640x640, more accurate, slower (fallback)
Both are trained on COCO (80 classes); class 14 is "bird".
"""
from typing import NamedTuple

import cv2
import numpy as np

BIRD_CLASS = 14


class Detection(NamedTuple):
    cx: int       # box centre, pixels of the input frame
    cy: int
    w: int        # box size, pixels
    h: int
    conf: float   # 0..1


class BirdModel:
    def __init__(self, model_path, kind="nanodet", conf=0.5, threads=3):
        if kind not in ("nanodet", "yolox"):
            raise ValueError("unknown model kind %r (use nanodet or yolox)"
                             % kind)
        cv2.setNumThreads(threads)
        self.kind = kind
        self.conf = conf
        self.net = cv2.dnn.readNet(model_path)
        if kind == "nanodet":
            self.input_size = (416, 416)
            self._nms_iou = 0.6
            self._nanodet_setup()
        else:
            self.input_size = (640, 640)
            self._nms_iou = 0.5
            self._yolox_setup()

    def detect(self, frame_bgr):
        """Birds in the frame: list of Detection, highest confidence first."""
        frame_h, frame_w = frame_bgr.shape[:2]
        # NanoDet was trained on BGR pictures (its mean/std are in BGR
        # order; the zoo demo's RGB conversion lowers its confidence,
        # 0.70 -> 0.57 on tests/data/pigeon.jpg). YOLOX takes RGB.
        if self.kind == "yolox":
            frame_bgr = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        img, scale, left, top = self._letterbox(frame_bgr)
        if self.kind == "nanodet":
            boxes, scores = self._nanodet_run(img)
        else:
            boxes, scores = self._yolox_run(img)

        # keep boxes whose best class is "bird", above the threshold
        bird = scores[:, BIRD_CLASS]
        keep = (scores.argmax(axis=1) == BIRD_CLASS) & (bird >= self.conf)
        boxes, bird = boxes[keep], bird[keep]
        if len(boxes) == 0:
            return []
        xywh = np.column_stack([boxes[:, :2], boxes[:, 2:] - boxes[:, :2]])
        idx = cv2.dnn.NMSBoxes(xywh.tolist(), bird.tolist(), self.conf,
                               self._nms_iou)
        idx = np.array(idx).reshape(-1)

        dets = []
        for i in idx:
            # back from the model's letterboxed picture to the frame
            x1, y1, x2, y2 = boxes[i]
            x1 = int(round(min(max((x1 - left) / scale, 0), frame_w)))
            x2 = int(round(min(max((x2 - left) / scale, 0), frame_w)))
            y1 = int(round(min(max((y1 - top) / scale, 0), frame_h)))
            y2 = int(round(min(max((y2 - top) / scale, 0), frame_h)))
            w, h = x2 - x1, y2 - y1
            if w > 0 and h > 0:
                dets.append(Detection(x1 + w // 2, y1 + h // 2, w, h,
                                      round(float(bird[i]), 2)))
        dets.sort(key=lambda d: d.conf, reverse=True)
        return dets

    # ---- shared ---------------------------------------------------------

    def _letterbox(self, img):
        """Resize keeping the shape, pad to the model size.
        Returns (picture, scale, left padding, top padding)."""
        size_h, size_w = self.input_size
        h, w = img.shape[:2]
        scale = min(size_h / h, size_w / w)
        new_w, new_h = int(w * scale), int(h * scale)
        if self.kind == "nanodet":            # centred, black border
            resized = cv2.resize(img, (new_w, new_h),
                                 interpolation=cv2.INTER_AREA)
            left, top = (size_w - new_w) // 2, (size_h - new_h) // 2
            pad = 0
        else:                                 # top-left, grey border
            resized = cv2.resize(img, (new_w, new_h),
                                 interpolation=cv2.INTER_LINEAR)
            left = top = 0
            pad = 114
        out = np.full((size_h, size_w, 3), pad, np.uint8)
        out[top:top + new_h, left:left + new_w] = resized
        return out, scale, left, top

    # ---- NanoDet --------------------------------------------------------

    def _nanodet_setup(self):
        self._strides = (8, 16, 32, 64)
        self._reg_max = 7
        self._project = np.arange(self._reg_max + 1, dtype=np.float32)
        self._mean = np.array([103.53, 116.28, 123.675], np.float32)
        self._std = np.array([57.375, 57.12, 58.395], np.float32)
        size_h, size_w = self.input_size
        self._anchors = []
        for stride in self._strides:
            xv, yv = np.meshgrid(np.arange(size_w // stride) * stride,
                                 np.arange(size_h // stride) * stride)
            self._anchors.append(np.column_stack(
                [xv.ravel() + 0.5 * (stride - 1),
                 yv.ravel() + 0.5 * (stride - 1)]))

    def _nanodet_run(self, img):
        """Returns boxes (N, 4: x1 y1 x2 y2, model pixels), scores (N, 80)."""
        x = (img.astype(np.float32) - self._mean) / self._std
        self.net.setInput(cv2.dnn.blobFromImage(x))
        outs = self.net.forward(self.net.getUnconnectedOutLayersNames())
        all_boxes, all_scores = [], []
        for stride, cls, reg, anchors in zip(self._strides, outs[::2],
                                             outs[1::2], self._anchors):
            cls = cls.reshape(-1, cls.shape[-1])
            # each side's distance is a softmax over reg_max+1 bins
            e = np.exp(reg.reshape(-1, self._reg_max + 1))
            dist = ((e / e.sum(axis=1, keepdims=True)) @ self._project)
            dist = dist.reshape(-1, 4) * stride
            all_boxes.append(np.column_stack([
                anchors[:, 0] - dist[:, 0], anchors[:, 1] - dist[:, 1],
                anchors[:, 0] + dist[:, 2], anchors[:, 1] + dist[:, 3]]))
            all_scores.append(cls)
        return np.concatenate(all_boxes), np.concatenate(all_scores)

    # ---- YOLOX ----------------------------------------------------------

    def _yolox_setup(self):
        grids, strides = [], []
        size_h, size_w = self.input_size
        for stride in (8, 16, 32):
            xv, yv = np.meshgrid(np.arange(size_w // stride),
                                 np.arange(size_h // stride))
            grids.append(np.column_stack([xv.ravel(), yv.ravel()]))
            strides.append(np.full((xv.size, 1), stride))
        self._grids = np.concatenate(grids).astype(np.float32)
        self._grid_strides = np.concatenate(strides).astype(np.float32)

    def _yolox_run(self, img):
        blob = np.transpose(img.astype(np.float32), (2, 0, 1))[np.newaxis]
        self.net.setInput(blob)
        out = self.net.forward(self.net.getUnconnectedOutLayersNames())[0][0]
        centre = (out[:, :2] + self._grids) * self._grid_strides
        size = np.exp(out[:, 2:4]) * self._grid_strides
        boxes = np.column_stack([centre - size / 2, centre + size / 2])
        scores = out[:, 4:5] * out[:, 5:]      # objectness * class score
        return boxes, scores
