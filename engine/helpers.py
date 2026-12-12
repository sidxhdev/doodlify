"""Drawing helpers: a doodle canvas, hand-drawn strokes, contour smoothing, wobble, shapes, chalk grain."""
from __future__ import annotations

from dataclasses import dataclass, replace

import cv2
import numpy as np

AA = cv2.LINE_AA
SHIFT = 4  # sub-pixel precision for OpenCV drawing (1/16 px)


@dataclass(frozen=True)
class Brush:
    """How a hand-drawn stroke looks. See Canvas.stroke."""

    texture: str = "solid"   # solid, crayon (waxy streaks, ragged edge) or marker (chisel tip)
    taper: float = 0.3       # width at the very ends of a stroke, as a fraction of the full width (1 = blunt)
    overshoot: float = 0.8   # open ends run on by this many widths; closed loops overlap their start by 2x this
    double: bool = False     # add a thinner second pass beside the first, like a quick re-trace
    pressure: float = 0.12   # slow changes in width along the stroke

    def but(self, **changes) -> Brush:
        return replace(self, **changes)


PLAIN = Brush(taper=1.0, overshoot=0.0, pressure=0.0)  # an even line, like the old Canvas.polyline
CRAYON = Brush(texture="crayon", taper=0.35, overshoot=1.0, pressure=0.15)
MARKER = Brush(texture="marker", taper=0.5, overshoot=0.6, pressure=0.08)
TEXTURES = ("solid", "crayon", "marker")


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
        self.front: Canvas | None = None  # styles put things here to draw them IN FRONT of the person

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

    def paint(self, cover: np.ndarray, x0: int, y0: int, color) -> None:
        """Lay paint over what is already drawn ("over" blending), so edges stay smooth where colours overlap.

        `cover` is a local coverage mask (uint8) placed at (x0, y0). `color` is one BGR colour,
        or an image the size of `cover`.
        """
        h, w = cover.shape
        a_box, c_box = self.a[y0:y0 + h, x0:x0 + w], self.col[y0:y0 + h, x0:x0 + w]
        count = cv2.countNonZero(cover)
        if count == 0:
            return
        if count > 0.3 * cover.size:  # a big filled shape: blending the whole box at once is faster
            m = cover.astype(np.float32) * (1 / 255)
            old = a_box.astype(np.float32) * (1 / 255)
            new = m + old * (1 - m)
            keep = (1 - m / np.maximum(new, 1e-6))[:, :, None]  # = old * (1 - m) / new, and 1 where m = 0
            src = np.asarray(color, np.float32)
            c_box[:] = (src * (1 - keep) + c_box * keep + 0.5).astype(np.uint8)
            a_box[:] = (new * 255 + 0.5).astype(np.uint8)
            return
        nz = cv2.findNonZero(cover)  # long thin strokes cover few pixels of a big box: touch only those
        nz = nz.reshape(-1, 2)
        xs, ys = nz[:, 0], nz[:, 1]
        a_img, c_img = a_box, c_box
        m = cover[ys, xs].astype(np.float32) / 255
        old = a_img[ys, xs].astype(np.float32) / 255
        new = m + old * (1 - m)
        keep = (1 - m / np.maximum(new, 1e-6))[:, None]
        src = np.asarray(color, np.float32)
        src = src[ys, xs] if src.ndim == 3 else src
        c_img[ys, xs] = (src * (1 - keep) + c_img[ys, xs] * keep + 0.5).astype(np.uint8)
        a_img[ys, xs] = (new * 255 + 0.5).astype(np.uint8)

    def stroke(self, pts, color, width: float, closed: bool = False, brush: Brush = PLAIN, rng=None,
               progress: float = 1.0) -> None:
        """A hand-drawn line through pts: thin at the ends, a little run-on, optionally textured.

        Closed shapes are drawn like a person would: once round, overlapping the start a little.
        `rng` makes the hand-drawn variation (start point, pressure, second pass, texture);
        the same seed gives the same stroke. `progress` (0-1) draws only the first part, for draw-on.
        """
        cover, x0, y0 = stroke_cover(pts, width, closed, brush, rng, progress, (self.h, self.w))
        if cover is not None:
            self.paint(cover, x0, y0, color)


# ---------- hand-drawn strokes ----------

def _arc(pts: np.ndarray) -> np.ndarray:
    """Distance along a polyline at each point."""
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])


def _resample_open(pts: np.ndarray, step: float) -> tuple[np.ndarray, np.ndarray]:
    s = _arc(pts)
    if s[-1] < 1e-6:
        return pts[:1], s[:1]
    t = np.linspace(0, s[-1], max(2, int(np.ceil(s[-1] / step)) + 1))
    return np.stack([np.interp(t, s, pts[:, 0]), np.interp(t, s, pts[:, 1])], 1).astype(np.float32), t


def _normals_open(pts: np.ndarray) -> np.ndarray:
    d = np.gradient(pts, axis=0) if len(pts) > 2 else np.repeat(pts[1:] - pts[:1], len(pts), 0)
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-6)


def hand_path(pts, width: float, closed: bool, brush: Brush, rng=None) -> tuple[np.ndarray, np.ndarray] | None:
    """Turn a shape into the path a hand would draw: (points, width at each point), as one open line."""
    pts = np.asarray(pts, np.float32).reshape(-1, 2)
    if len(pts) < 2 or width <= 0:
        return None
    if closed:
        # Start somewhere along the loop, go once round, then overlap the start a little, drifting outward.
        if rng is not None:
            pts = np.roll(pts, -int(rng.integers(len(pts))), 0)
        ring = np.vstack([pts, pts[:1]])
        s = _arc(ring)
        over = min(0.2 * s[-1], 2 * brush.overshoot * width)
        if over > 0:
            k = int(np.searchsorted(s, over))
            extra = ring[1:k + 2]
            out = extra - pts.mean(0)
            out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-6
            ring = np.vstack([ring, extra + out * np.linspace(0, 0.45 * width, len(extra))[:, None]])
        pts = ring
    pts, s = _resample_open(pts, max(0.75, 0.35 * width))
    if len(pts) < 2:
        return None
    if not closed and brush.overshoot > 0:  # run on a little past both ends
        k = min(len(pts) - 1, 2)
        ends = []
        for a, b in ((pts[0], pts[k]), (pts[-1], pts[-1 - k])):
            d = a - b
            ends.append(a + d / (np.linalg.norm(d) + 1e-6) * brush.overshoot * width)
        pts, s = _resample_open(np.vstack([ends[0], pts, ends[1]]), max(0.75, 0.35 * width))
    total = s[-1]
    prof = np.ones(len(pts), np.float32)
    if brush.taper < 1 and total > 0:
        ramp = max(1e-3, min(0.3 * total, 2.5 * width + 0.1 * total))
        e = np.clip(np.minimum(s, total - s) / ramp, 0, 1)
        prof = brush.taper + (1 - brush.taper) * e * e * (3 - 2 * e)
        prof *= 0.93 + 0.07 * np.sin(np.pi * s / total)  # a little fuller in the middle
    if brush.pressure and rng is not None:
        p1, p2 = rng.uniform(0, 2 * np.pi, 2)
        wave = 0.65 * np.sin(s / (5 * width + 8) + p1) + 0.35 * np.sin(s / (1.7 * width + 3) + p2)
        prof = prof * (1 + brush.pressure * wave)
    return pts, (width * prof).astype(np.float32)


def _second_pass(pts: np.ndarray, widths: np.ndarray, rng) -> tuple[np.ndarray, np.ndarray]:
    """A quick re-trace beside the main line: thinner, a little off, and not quite as long."""
    rng = rng if rng is not None else np.random.default_rng(0)
    n = len(pts)
    a, b = int(rng.uniform(0.0, 0.12) * n), int(rng.uniform(0.85, 1.0) * n)
    if b - a < 3:
        return pts, widths
    p, w = pts[a:b], widths[a:b]
    s = np.linspace(0, 1, len(p))
    side = rng.choice([-1, 1]) * (0.45 + 0.25 * np.sin(2 * np.pi * (s * rng.uniform(0.6, 1.4) + rng.uniform())))
    p = p + _normals_open(p) * (side * w)[:, None]
    ramp = np.clip(np.minimum(s, 1 - s) / 0.15, 0, 1)
    return p.astype(np.float32), (w * 0.55 * (0.3 + 0.7 * ramp)).astype(np.float32)


def _cut(pts: np.ndarray, widths: np.ndarray, frac: float) -> tuple[np.ndarray, np.ndarray]:
    """The first `frac` of a path, for drawing it on bit by bit."""
    if frac >= 1:
        return pts, widths
    s = _arc(pts)
    end = frac * s[-1]
    k = int(np.searchsorted(s, end))
    if k <= 0:
        return pts[:1], widths[:1]
    t = (end - s[k - 1]) / max(s[k] - s[k - 1], 1e-6)
    tip = pts[k - 1] + t * (pts[k] - pts[k - 1])
    return np.vstack([pts[:k], tip]).astype(np.float32), np.append(widths[:k], widths[k - 1])


def _ribbon(cover: np.ndarray, pts: np.ndarray, widths: np.ndarray) -> None:
    """A smooth line whose width changes along it: a trapezoid per segment plus round joints."""
    one = 1 << SHIFT
    d = np.diff(pts, axis=0)
    ln = np.linalg.norm(d, axis=1)
    n = np.stack([-d[:, 1], d[:, 0]], 1) / (ln[:, None] + 1e-6)
    h0, h1 = (widths[:-1] / 2)[:, None], (widths[1:] / 2)[:, None]
    quads = np.stack([pts[:-1] + n * h0, pts[1:] + n * h1, pts[1:] - n * h1, pts[:-1] - n * h0], 1)
    for q, l in zip(np.round(quads * one).astype(np.int32), ln, strict=True):
        if l > 1e-3:
            cv2.fillConvexPoly(cover, q, 255, AA, SHIFT)
    for (x, y), w in zip(np.round(pts * one).astype(np.int32), widths, strict=True):
        cv2.circle(cover, (int(x), int(y)), max(1, int(w / 2 * one)), 255, -1, AA, SHIFT)


# Brush tips for the textured brushes, made once and reused: (texture, size, direction, variant) -> tip.
_TIPS: dict[tuple, np.ndarray] = {}
_DIRS = 24        # crayon tips are turned to follow the stroke, in 15 degree steps
_MARKER_ANGLE = -0.6  # a chisel marker is held at one angle, so its line is thinner in one direction
_TIP_GROW = {"crayon": 1.2, "marker": 1.15}  # textured tips have soft, broken edges: grow them to keep the line weight


def _tip(texture: str, d: int, direction: int, variant: int) -> np.ndarray:
    key = (texture, d, direction, variant)
    tip = _TIPS.get(key)
    if tip is not None:
        return tip
    size = d + 3
    c = (size - 1) / 2
    yy, xx = np.mgrid[:size, :size].astype(np.float32) - c
    # Same seed for every direction, so streaks keep their place across the line as it turns.
    rng = np.random.default_rng(1000 * d + variant)
    r = d / 2
    if texture == "crayon":
        ang = direction * 2 * np.pi / _DIRS
        across = -xx * np.sin(ang) + yy * np.cos(ang)
        theta = np.arctan2(yy, xx) - ang
        k1, k2 = rng.uniform(0, 2 * np.pi, 2)
        edge = r * (1 + 0.1 * np.sin(3 * theta + k1) + 0.06 * np.sin(7 * theta + k2))
        a = np.clip(edge - np.hypot(xx, yy) + 0.5, 0, 1)
        for _ in range(int(rng.integers(1, 3))):  # faint waxy streaks along the stroke, mostly near the sides
            o = rng.choice([-1, 1]) * rng.uniform(0.15, 0.4) * d
            wid = max(0.4, rng.uniform(0.03, 0.06) * d)
            a *= 1 - rng.uniform(0.2, 0.4) * np.exp(-(((across - o) / wid) ** 2))
    else:  # marker: a chisel tip with slightly soft sides
        u = xx * np.cos(_MARKER_ANGLE) + yy * np.sin(_MARKER_ANGLE)
        v = -xx * np.sin(_MARKER_ANGLE) + yy * np.cos(_MARKER_ANGLE)
        rr = np.hypot(u / r, v / (0.72 * r))
        a = np.clip((1 - rr) * r * 0.72 + 0.5, 0, 1)
    tip = (a * 255).astype(np.uint8)
    _TIPS[key] = tip
    return tip


def _stamps(cover: np.ndarray, pts: np.ndarray, widths: np.ndarray, texture: str, rng) -> None:
    """Press a textured brush tip along the path."""
    s = _arc(pts)
    step = max(0.6, 0.2 * float(np.median(widths)))
    t = np.arange(0, s[-1] + 1e-6, step)
    px, py = np.interp(t, s, pts[:, 0]), np.interp(t, s, pts[:, 1])
    ws = np.interp(t, s, widths)
    ang = np.arctan2(np.gradient(py), np.gradient(px)) if len(t) > 1 else np.zeros(1)
    dirs = np.round(ang / (2 * np.pi / _DIRS)).astype(int) % _DIRS
    rng = rng if rng is not None else np.random.default_rng(0)
    n = len(t)
    # Change tips now and then, so streaks start and stop.
    runs = rng.integers(20, 60, n // 20 + 2)
    variants = np.repeat(rng.integers(0, 4, len(runs)), runs)[:n]
    ds = np.maximum(2, np.rint(ws * _TIP_GROW.get(texture, 1.0))).astype(int)
    ks = ds + 3
    x0s = np.rint(px - (ks - 1) / 2).astype(int)
    y0s = np.rint(py - (ks - 1) / 2).astype(int)
    if texture != "crayon":
        dirs = np.zeros(n, int)
    H, W = cover.shape
    for x0, y0, d, k, dr, v in zip(x0s.tolist(), y0s.tolist(), ds.tolist(), ks.tolist(), dirs.tolist(),
                                   variants.tolist(), strict=True):
        tip = _tip(texture, d, dr, v)
        if x0 >= 0 and y0 >= 0 and x0 + k <= W and y0 + k <= H:
            win = cover[y0:y0 + k, x0:x0 + k]
            np.maximum(win, tip, out=win)
            continue
        xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + k, W), min(y0 + k, H)
        if xa < xb and ya < yb:
            win = cover[ya:yb, xa:xb]
            np.maximum(win, tip[ya - y0:yb - y0, xa - x0:xb - x0], out=win)


def stroke_cover(pts, width: float, closed: bool, brush: Brush, rng, progress: float,
                 frame_hw: tuple[int, int]) -> tuple[np.ndarray | None, int, int]:
    """Coverage mask of one hand-drawn stroke, cropped to where it is: (mask, x0, y0)."""
    path = hand_path(pts, width, closed, brush, rng)
    if path is None or progress <= 0:
        return None, 0, 0
    passes = [path]
    if brush.double:
        passes.append(_second_pass(*path, rng))
    passes = [_cut(p, w, progress) for p, w in passes]
    allp = np.vstack([p for p, _ in passes])
    pad = float(max(w.max() for _, w in passes)) * 1.3 + 3
    h, w = frame_hw
    x0, y0 = max(0, int(np.floor(allp[:, 0].min() - pad))), max(0, int(np.floor(allp[:, 1].min() - pad)))
    x1, y1 = min(w, int(np.ceil(allp[:, 0].max() + pad))), min(h, int(np.ceil(allp[:, 1].max() + pad)))
    if x1 <= x0 or y1 <= y0:
        return None, 0, 0
    cover = np.zeros((y1 - y0, x1 - x0), np.uint8)
    for p, wd in passes:
        p = p - np.float32([x0, y0])
        if brush.texture == "solid":
            _ribbon(cover, p, wd)
        else:
            _stamps(cover, p, wd, brush.texture, rng)
    return cover, x0, y0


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
    """Blend the doodles over the frame, but behind the subject (in front of it when subject_alpha is None)."""
    x, y, w, h = cv2.boundingRect(canvas.a)  # only blend where something is drawn
    if w == 0 or h == 0:
        return frame
    box = (slice(y, y + h), slice(x, x + w))
    a = canvas.a[box].astype(np.uint16)
    if subject_alpha is not None:
        a = a * (255 - subject_alpha[box].astype(np.uint16)) // 255
    a3 = a[:, :, None]
    out = frame.copy()
    out[box] = ((frame[box].astype(np.uint16) * (255 - a3) + canvas.col[box].astype(np.uint16) * a3) // 255
                ).astype(np.uint8)
    return out
