"""Drawing helpers: a doodle canvas, contour smoothing, wobble, star shapes, chalk grain."""
from __future__ import annotations

import cv2
import numpy as np

AA = cv2.LINE_AA
SHIFT = 4  # sub-pixel precision for OpenCV drawing (1/16 px)


def unit(w: int, h: int) -> float:
    """Size unit: 1.0 for a 1280 px frame, so line widths scale with resolution."""
    return max(w, h) / 1280.0


def _fix(pts) -> np.ndarray:
    return np.round(np.asarray(pts, np.float32).reshape(-1, 2) * (1 << SHIFT)).astype(np.int32).reshape(-1, 1, 2)


class Canvas:
    """A colour layer plus an alpha layer. Everything drawn here goes on top of the frame."""

    def __init__(self, h: int, w: int):
        self.h, self.w = h, w
        self.col = np.zeros((h, w, 3), np.uint8)
        self.a = np.zeros((h, w), np.uint8)

    # The colour layer is drawn 2 px wider without anti-aliasing, and the alpha layer
    # with anti-aliasing. That keeps soft edges from turning dark when blended.
    def polyline(self, pts, color, thick, closed=False):
        if len(pts) < 2:
            return
        p, t = _fix(pts), max(1, int(round(thick)))
        cv2.polylines(self.col, [p], closed, color, t + 2, cv2.LINE_8, SHIFT)
        cv2.polylines(self.a, [p], closed, 255, t, AA, SHIFT)

    def line(self, a, b, color, thick):
        self.polyline(np.array([a, b], np.float32), color, thick)

    def fill(self, pts, color):
        p = _fix(pts)
        cv2.fillPoly(self.col, [p], color, cv2.LINE_8, SHIFT)
        cv2.polylines(self.col, [p], True, color, 2, cv2.LINE_8, SHIFT)
        cv2.fillPoly(self.a, [p], 255, AA, SHIFT)

    def dot(self, c, r, color):
        """A filled circle."""
        one = 1 << SHIFT
        cc = (int(round(c[0] * one)), int(round(c[1] * one)))
        rr = max(1, int(round(r * one)))
        cv2.circle(self.col, cc, rr + one, color, -1, cv2.LINE_8, SHIFT)
        cv2.circle(self.a, cc, rr, 255, -1, AA, SHIFT)

    def fill_hatched(self, pts, color, hatch_color, spacing, thick, angle=np.pi / 4):
        """Fill a polygon and add diagonal hatching lines inside it."""
        self.fill(pts, color)
        pts = np.asarray(pts, np.float32)
        x0, y0 = np.floor(pts.min(0)).astype(int) - 2
        x1, y1 = np.ceil(pts.max(0)).astype(int) + 2
        x0, y0 = max(x0, 0), max(y0, 0)
        x1, y1 = min(x1, self.w), min(y1, self.h)
        if x1 <= x0 or y1 <= y0:
            return
        pw, ph = x1 - x0, y1 - y0
        inside = np.zeros((ph, pw), np.uint8)
        cv2.fillPoly(inside, [_fix(pts - [x0, y0])], 255, cv2.LINE_8, SHIFT)
        inside = cv2.erode(inside, np.ones((3, 3), np.uint8))
        lines = np.zeros((ph, pw), np.uint8)
        d = np.array([np.cos(angle), np.sin(angle)])
        n = np.array([-d[1], d[0]])
        diag = float(np.hypot(pw, ph))
        c = np.array([pw / 2, ph / 2])
        for k in np.arange(-diag / 2, diag / 2, max(spacing, 2)):
            a, b = c + n * k - d * diag, c + n * k + d * diag
            cv2.line(lines, tuple(np.int32(a)), tuple(np.int32(b)), 255, max(1, int(round(thick))), cv2.LINE_8)
        sel = (lines > 0) & (inside > 0)
        self.col[y0:y1, x0:x1][sel] = hatch_color


def smooth_closed(pts: np.ndarray, win: int) -> np.ndarray:
    n = len(pts)
    win = int(min(win, n // 2))
    if win <= 1:
        return pts
    k = np.ones(win) / win
    pad = np.concatenate([pts[-win:], pts, pts[:win]])
    out = np.stack([np.convolve(pad[:, i], k, mode="same") for i in range(2)], 1)
    return out[win:win + n].astype(np.float32)


def resample_closed(pts: np.ndarray, step: float) -> np.ndarray:
    p = np.vstack([pts, pts[:1]])
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    total = float(seg.sum())
    if total < step * 6:
        return pts
    s = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, total, max(8, int(total / step)), endpoint=False)
    return np.stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])], 1).astype(np.float32)


def normals_closed(pts: np.ndarray) -> np.ndarray:
    d = np.roll(pts, -1, 0) - np.roll(pts, 1, 0)
    n = np.stack([d[:, 1], -d[:, 0]], 1)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-6)


def wobble(pts: np.ndarray, amp: float, waves: float, phase: float, rng=None, jitter: float = 0.0) -> np.ndarray:
    """Push a closed curve in and out along its normals for a hand-drawn look."""
    n = len(pts)
    s = np.arange(n) / n * 2 * np.pi
    off = amp * (0.7 * np.sin(waves * s + phase) + 0.3 * np.sin((2 * waves + 1) * s + 1.7 * phase))
    if jitter and rng is not None:
        noise = rng.normal(0, jitter, n)
        off += smooth_closed(np.stack([noise, noise], 1), 7)[:, 0]
    return (pts + normals_closed(pts) * off[:, None]).astype(np.float32)


def mask_contours(binary: np.ndarray, min_frac: float = 0.05) -> list[np.ndarray]:
    """Outer contours of a binary mask, ignoring ones much smaller than the biggest."""
    cs, _ = cv2.findContours(binary.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs:
        return []
    areas = [cv2.contourArea(c) for c in cs]
    big = max(areas)
    return [c[:, 0, :].astype(np.float32) for c, a in zip(cs, areas, strict=True)
            if a >= min_frac * big and len(c) >= 8]


def split_at_border(pts: np.ndarray, w: int, h: int, margin: float) -> list[tuple[np.ndarray, bool]]:
    """Cut a closed curve where it runs along the frame edge, so no line is drawn along the border.

    Returns (points, closed) pieces.
    """
    ok = (pts[:, 0] > margin) & (pts[:, 0] < w - 1 - margin) & (pts[:, 1] > margin) & (pts[:, 1] < h - 1 - margin)
    if ok.all():
        return [(pts, True)]
    if not ok.any():
        return []
    start = int(np.argmin(ok))  # begin at a cut so pieces do not wrap around
    pts, ok = np.roll(pts, -start, 0), np.roll(ok, -start)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], ok.astype(np.int8), [0]])))
    return [(pts[a:b], False) for a, b in zip(edges[::2], edges[1::2], strict=True) if b - a >= 4]


def distance_outside(mask_half: np.ndarray) -> np.ndarray:
    """For every pixel, how far it is from the subject (0 inside the subject)."""
    return cv2.distanceTransform((mask_half < 128).astype(np.uint8), cv2.DIST_L2, 5)


def outline_strokes(dist: np.ndarray, radius: float, blur: float, threshold: float, min_frac: float,
                    frame_size: tuple[int, int], smooth: int, step: float, amp: float, waves: float,
                    phase: float, rng, jitter: float) -> list[tuple[np.ndarray, bool]]:
    """A hand-drawn line `radius` px (at mask resolution) outside the subject, in frame pixels.

    The shape is blurred and re-thresholded to round it off, then smoothed, resampled and
    wobbled. Returns (points, closed) pieces ready for Canvas.polyline.
    """
    w, h = frame_size
    scale = w / dist.shape[1]
    shape = cv2.GaussianBlur((dist <= radius).astype(np.float32), (0, 0), blur) > threshold
    pieces = []
    for contour in mask_contours(shape, min_frac):
        pts = resample_closed(smooth_closed(contour * scale, smooth), step)
        pts = wobble(pts, amp, waves, phase, rng, jitter)
        pieces += split_at_border(pts, w, h, 2 * scale)
    return pieces


def star_points(c, r_out: float, r_in: float, n: int = 5, rot: float = 0.0) -> np.ndarray:
    ang = rot - np.pi / 2 + np.arange(2 * n) * np.pi / n
    r = np.where(np.arange(2 * n) % 2 == 0, r_out, r_in)
    return np.stack([c[0] + r * np.cos(ang), c[1] + r * np.sin(ang)], 1).astype(np.float32)


def spiral_points(c, r: float, turns: float, rot: float = 0.0, steps: int = 90) -> np.ndarray:
    th = np.linspace(0, turns * 2 * np.pi, steps)
    rr = r * th / th[-1]
    return np.stack([c[0] + rr * np.cos(th + rot), c[1] + rr * np.sin(th + rot)], 1).astype(np.float32)


class Grain:
    """Chalk/crayon texture: a noise tile that eats bits out of the doodle alpha."""

    def __init__(self, h: int, w: int, seed: int = 1, strength: float = 0.4):
        rng = np.random.default_rng(seed)
        tile = cv2.GaussianBlur(rng.random((256, 256)).astype(np.float32), (0, 0), 0.7)
        tile = (tile - tile.min()) / (tile.max() - tile.min())
        tile = (1 - strength) + strength * tile
        tile[rng.random((256, 256)) < 0.03] *= 0.45
        self.h, self.w = h, w
        self.big = np.tile((tile * 255).astype(np.uint8), (h // 256 + 2, w // 256 + 2))

    def apply(self, a: np.ndarray, boil: int) -> np.ndarray:
        oy, ox = np.random.default_rng(boil + 99).integers(0, 256, 2)
        g = self.big[oy:oy + self.h, ox:ox + self.w]
        return (a.astype(np.uint16) * g // 255).astype(np.uint8)


def composite(frame: np.ndarray, canvas: Canvas, subject_alpha: np.ndarray | None) -> np.ndarray:
    """Blend the doodles over the frame, but behind the subject."""
    a = canvas.a.astype(np.uint16)
    if subject_alpha is not None:
        a = a * (255 - subject_alpha.astype(np.uint16)) // 255
    a3 = a[:, :, None]
    out = (frame.astype(np.uint16) * (255 - a3) + canvas.col.astype(np.uint16) * a3) // 255
    return out.astype(np.uint8)
