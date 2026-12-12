"""Estimate how far away each pixel is (Depth Anything V2 Small, ONNX)."""
from __future__ import annotations

import cv2
import numpy as np

from .models import session

_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
_STD = np.array([0.229, 0.224, 0.225], np.float32)


class DepthEstimator:
    def __init__(self, device: str = "auto", log=print, size: int = 518):
        self.sess = session("depth", device, log)
        self.inp = self.sess.get_inputs()[0].name
        self.size = size

    def predict(self, bgr: np.ndarray) -> np.ndarray:
        """Return nearness in 0..1 at the image size: 1 = closest, 0 = farthest."""
        h, w = bgr.shape[:2]
        s = self.size / max(h, w)
        nh = max(14, int(round(h * s / 14)) * 14)
        nw = max(14, int(round(w * s / 14)) * 14)
        x = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_CUBIC)[:, :, ::-1].astype(np.float32) / 255.0
        x = ((x - _MEAN) / _STD).transpose(2, 0, 1)[None]
        d = self.sess.run(None, {self.inp: np.ascontiguousarray(x)})[0][0]
        d = cv2.resize(d.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
        lo, hi = np.percentile(d, 1), np.percentile(d, 99)
        return np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1).astype(np.float32)
