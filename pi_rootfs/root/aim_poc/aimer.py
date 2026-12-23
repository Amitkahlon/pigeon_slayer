"""When to aim at a bird, and how far (no camera or servo code here).

Feed it every processed frame: update(frame_t_ms, detections, now_ms).
It returns a servo change (dpan, dtilt) in degrees when it is time to move,
otherwise None. Rules:
  - only birds with confidence >= conf count, the best one first;
  - the same bird (within max_jump_px) in `confirm` frames in a row;
  - frames taken before the last move + settle_ms are ignored (the picture
    was still moving) and start the confirmation again;
  - no move if the bird is within dead_band pixels of the centre.
"""
import math

from aim import correction


class Aimer:
    def __init__(self, cal, img_w, img_h, conf=0.65, confirm=2, dead_band=30,
                 settle_ms=700, max_jump_px=150):
        self.cal, self.img_w, self.img_h = cal, img_w, img_h
        self.conf, self.confirm = conf, confirm
        self.dead_band, self.settle_ms = dead_band, settle_ms
        self.max_jump_px = max_jump_px
        self.moved_at = -math.inf
        self.streak = 0
        self.last = None         # the bird seen in the previous counted frame

    def update(self, frame_t_ms, dets, now_ms):
        if frame_t_ms < self.moved_at + self.settle_ms:
            self.streak, self.last = 0, None
            return None
        birds = [d for d in dets if d.conf >= self.conf]
        if not birds:
            self.streak, self.last = 0, None
            return None
        bird = max(birds, key=lambda d: d.conf)
        if (self.last is not None and
                math.hypot(bird.cx - self.last.cx, bird.cy - self.last.cy)
                <= self.max_jump_px):
            self.streak += 1
        else:
            self.streak = 1
        self.last = bird
        if self.streak < self.confirm:
            return None
        dpan, dtilt = correction(self.cal, bird.cx, bird.cy, self.img_w,
                                 self.img_h, self.dead_band)
        if dpan == dtilt == 0:
            return None
        self.moved_at = now_ms
        self.streak, self.last = 0, None
        return dpan, dtilt
