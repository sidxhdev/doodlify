"""Turn one photo into a short 3D-looking clip ("spatial scene").

The photo is split into two layers using the person mask and a depth map:
  * the subject (moved as one rigid piece, so faces never warp), and
  * the background (each pixel moves by its own depth, with the hole behind the
    subject filled in).
A virtual camera then moves gently: near things move and grow more than far things.
"""
from __future__ import annotations

import cv2
import numpy as np


def ease(t: float) -> float:
    return t * t * (3 - 2 * t)


# Each motion maps t in [0, 1] to (zoom, pan_x, pan_y). Pans are a fraction of the frame width.
MOTIONS = {
    "push": lambda t: (0.10 * ease(t), 0.025 * (2 * ease(t) - 1), 0.0),
    "orbit": lambda t: (0.05, 0.030 * np.sin(2 * np.pi * t), 0.015 * np.cos(2 * np.pi * t)),
    "sway": lambda t: (0.03, 0.035 * np.sin(2 * np.pi * t), 0.0),
}
LOOPING = {"orbit", "sway"}


class View:
    """Maps a point of the original photo (at nearness d) to where it is in the current frame.

    For a normal video this is the identity.
    """

    def __init__(self, w, h, base=1.0, zoom=0.0, px=0.0, py=0.0, focal=0.0, bg_depth=None):
        self.w, self.h = w, h
        self.cx, self.cy = (w - 1) / 2, (h - 1) / 2
        self.base, self.zoom, self.px, self.py, self.focal = base, zoom, px, py, focal
        self._bg_depth = bg_depth

    def scale(self, d):
        return self.base * (1 + self.zoom * d)

    def shift(self, d):
        return self.px * self.w * (d - self.focal), self.py * self.w * (d - self.focal)

    def project(self, p, d):
        s = self.scale(d)
        tx, ty = self.shift(d)
        return np.array([self.cx + s * (p[0] - self.cx) + tx, self.cy + s * (p[1] - self.cy) + ty], np.float32)

    def bg_depth(self, p) -> float:
        if self._bg_depth is None:
            return 0.0
        x = int(np.clip(p[0], 0, self.w - 1))
        y = int(np.clip(p[1], 0, self.h - 1))
        return float(self._bg_depth[y, x])


def _disk(radius: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))


def _inpaint(img: np.ndarray, hole: np.ndarray) -> np.ndarray:
    """Fill the hole behind the subject. Pixels outside the hole are left exactly as they were.

    The fill is computed at up to 640 px (fast enough) and only pasted inside the hole,
    with a soft edge that stays inside it, so no blur spreads onto the real background.
    """
    h, w = img.shape[:2]
    s = min(1.0, 640 / max(h, w))
    small = cv2.resize(img, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
    shole = cv2.resize(hole, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST)
    shole = cv2.dilate((shole > 0).astype(np.uint8), np.ones((3, 3), np.uint8))
    filled = cv2.inpaint(small, shole * 255, 5, cv2.INPAINT_TELEA)
    up = cv2.resize(filled, (w, h), interpolation=cv2.INTER_CUBIC)
    inside = hole.astype(np.float32)
    feather = (cv2.GaussianBlur(inside, (0, 0), 1.5) * inside)[:, :, None]
    return (img * (1 - feather) + up * feather).astype(np.uint8)


def _fill_depth(depth: np.ndarray, hole: np.ndarray) -> np.ndarray:
    """Guess the background depth behind the subject from the depth around it."""
    h, w = depth.shape
    valid = 1.0 - hole.astype(np.float32)
    sigma = max(h, w) / 25
    num = cv2.GaussianBlur(depth * valid, (0, 0), sigma)
    den = cv2.GaussianBlur(valid, (0, 0), sigma)
    fallback = float(np.median(depth[valid > 0])) if valid.any() else 0.3
    fill = np.where(den > 1e-3, num / np.maximum(den, 1e-6), fallback)
    out = np.where(hole > 0, fill, depth).astype(np.float32)
    return cv2.GaussianBlur(out, (0, 0), max(h, w) / 200)


class Scene:
    def __init__(self, img: np.ndarray, subject: np.ndarray, depth: np.ndarray, motion: str = "push"):
        h, w = img.shape[:2]
        self.w, self.h = w, h
        self.img = img
        self.motion = MOTIONS[motion]

        # Subject layer: sharpen the soft mask a little and pull it in by a pixel to hide halos.
        alpha = np.clip((subject - 0.25) / 0.5, 0, 1).astype(np.float32)
        alpha = cv2.erode(alpha, np.ones((3, 3), np.uint8))
        self.alpha = cv2.GaussianBlur(alpha, (0, 0), 0.8)
        hard = self.alpha > 0.5
        self.has_subject = bool(hard.sum() > 0.005 * h * w)
        self.d_subj = float(np.median(depth[hard])) if self.has_subject else 0.5

        # Background layer: remove the subject and fill the hole.
        if self.has_subject:
            # Picture: replace only where the person is, plus a few pixels so the fill does not
            # pick up hair or skin colours. Everything else keeps the real, sharp background.
            grow = max(3, round(0.005 * max(h, w)))
            hole = cv2.dilate((subject > 0.1).astype(np.uint8), _disk(grow))
            self.bg = _inpaint(img, hole)
            # Depth: use a wider band, so the person's own depth does not leak into the background.
            grow = round(0.03 * max(h, w)) + 6
            self.bg_depth = _fill_depth(depth, cv2.dilate(hard.astype(np.uint8), _disk(grow)))
        else:
            self.bg = img
            self.bg_depth = cv2.GaussianBlur(depth, (0, 0), max(h, w) / 200)

        # Overscan: zoom in a little so moving layers never show an empty edge.
        ts = np.linspace(0, 1, 50)
        max_px = max(abs(self.motion(t)[1]) for t in ts)
        max_py = max(abs(self.motion(t)[2]) for t in ts)
        reach = max(self.d_subj, 1 - self.d_subj)
        self.base = 1.01 + 2 * max(max_px, max_py * w / h) * reach

        self.gx, self.gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))

    def view(self, t: float) -> View:
        zoom, px, py = (float(x) for x in self.motion(t))
        return View(self.w, self.h, self.base, zoom, px, py, self.d_subj, self.bg_depth)

    def render(self, t: float):
        """Return (frame, subject_alpha_u8, view) for time t in [0, 1]."""
        v = self.view(t)
        cx, cy = v.cx, v.cy
        # Background: for each output pixel find the source pixel (2 refinement passes).
        d = self.bg_depth
        for _ in range(2):
            s = v.base * (1 + v.zoom * d)
            tx = v.px * self.w * (d - v.focal)
            ty = v.py * self.w * (d - v.focal)
            mx = (cx + (self.gx - cx - tx) / s).astype(np.float32)
            my = (cy + (self.gy - cy - ty) / s).astype(np.float32)
            d = cv2.remap(self.bg_depth, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        frame = cv2.remap(self.bg, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

        if not self.has_subject:
            return frame, np.zeros((self.h, self.w), np.uint8), v

        # Subject: one rigid transform at the subject's depth.
        s = v.scale(self.d_subj)
        tx, ty = v.shift(self.d_subj)
        m = np.float32([[s, 0, cx - s * cx + tx], [0, s, cy - s * cy + ty]])
        subj = cv2.warpAffine(self.img, m, (self.w, self.h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        a = cv2.warpAffine(self.alpha, m, (self.w, self.h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        a3 = a[:, :, None]
        frame = (frame * (1 - a3) + subj * a3).astype(np.uint8)
        return frame, (a * 255).astype(np.uint8), v
