"""Find people in an image (soft mask, 0..1) and clean the mask up."""
from __future__ import annotations

import cv2
import numpy as np

from .models import session

_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
_STD = np.array([0.229, 0.224, 0.225], np.float32)


class PersonSegmenter:
    def __init__(self, device: str = "auto", log=print):
        self.sess = session("person", device, log)
        self.inp = self.sess.get_inputs()[0].name

    @property
    def on_gpu(self) -> bool:
        return "CUDAExecutionProvider" in self.sess.get_providers()

    def _run(self, bgr: np.ndarray) -> np.ndarray:
        h, w = bgr.shape[:2]
        x = cv2.resize(bgr, (320, 320), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32)
        x /= max(float(x.max()), 1e-6)
        x = ((x - _MEAN) / _STD).transpose(2, 0, 1)[None]
        y = self.sess.run(None, {self.inp: np.ascontiguousarray(x)})[0][0, 0]
        # The model ends in a sigmoid, so the raw output is already a 0..1 probability.
        # (No min-max stretch: that would turn "nobody here" into a fake person.)
        return cv2.resize(np.clip(y, 0, 1), (w, h), interpolation=cv2.INTER_LINEAR)

    def mask(self, bgr: np.ndarray, crowd: bool = False) -> np.ndarray:
        """Soft person mask at the size of `bgr`.

        crowd=True also runs the model on 3 overlapping half-width tiles and keeps the
        per-pixel max, so small people in a group are found more reliably.
        """
        out = self._run(bgr)
        if crowd:
            h, w = bgr.shape[:2]
            tw = w // 2
            for x0 in (0, w // 4, w - tw):
                tile = self._run(bgr[:, x0:x0 + tw])
                np.maximum(out[:, x0:x0 + tw], tile, out=out[:, x0:x0 + tw])
        return out


def clean_mask(soft: np.ndarray, min_frac: float = 0.02, keep_frac: float = 0.11) -> np.ndarray:
    """Remove specks and stray objects from a soft mask. Returns a soft mask (float32 0..1)."""
    h, w = soft.shape
    k = max(3, int(round(min(h, w) / 120)) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    b = (soft > 0.5).astype(np.uint8)
    b = cv2.morphologyEx(b, cv2.MORPH_OPEN, kernel)
    b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, kernel)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(b, 8)
    if n <= 1:
        return np.zeros_like(soft, np.float32)
    areas = stats[1:, cv2.CC_STAT_AREA]
    biggest = areas.max()
    if biggest < min_frac * h * w:
        return np.zeros_like(soft, np.float32)  # nobody in shot
    keep = 1 + np.nonzero(areas >= keep_frac * biggest)[0]
    region = np.isin(labels, keep).astype(np.uint8)
    region = cv2.dilate(region, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1)))
    return (soft * region).astype(np.float32)


def subject_from_depth(depth: np.ndarray) -> np.ndarray:
    """Fallback when no person is found: use the closest object as the subject."""
    h, w = depth.shape
    thr = max(0.6, float(np.percentile(depth, 85)))
    b = (depth > thr).astype(np.uint8)
    b = cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(b, 8)
    if n <= 1:
        return np.zeros_like(depth, np.float32)
    # Prefer a big blob that is not as wide as the whole picture (that is usually the floor).
    areas = stats[1:, cv2.CC_STAT_AREA].astype(np.float64)
    areas[stats[1:, cv2.CC_STAT_WIDTH] > 0.9 * w] *= 0.3
    best = 1 + int(np.argmax(areas))
    if stats[best, cv2.CC_STAT_AREA] < 0.02 * h * w:
        return np.zeros_like(depth, np.float32)
    m = (labels == best).astype(np.float32)
    return cv2.GaussianBlur(m, (0, 0), 2)
