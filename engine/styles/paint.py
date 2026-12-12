"""Paint style: a thick white wavy outline around the group, plus bright painted wall doodles."""
from __future__ import annotations

import numpy as np

from ..helpers import Canvas, Grain, distance_outside, outline_strokes, spiral_points, star_points, unit

# Colours are BGR.
PINK = (170, 60, 255)
YELLOW = (0, 235, 255)
PURPLE = (200, 60, 150)
TEAL = (190, 185, 20)
RED = (50, 50, 235)
NAVY = (110, 40, 25)
LIGHT_BLUE = (255, 215, 140)
ORANGE = (0, 140, 255)
WHITE = (255, 255, 255)
SHADOW = (95, 95, 95)

# (kind, x, y as a fraction of the frame, size as a fraction of the shorter side, colour)
WALL = [
    ("sunburst", 0.12, 0.16, 0.12, PINK),
    ("zigzag", 0.07, 0.50, 0.09, YELLOW),
    ("spiral", 0.30, 0.10, 0.06, PURPLE),
    ("spiral", 0.78, 0.74, 0.05, PURPLE),
    ("arcs", 0.68, 0.13, 0.08, TEAL),
    ("dashes", 0.45, 0.07, 0.08, RED),
    ("star", 0.89, 0.25, 0.07, NAVY),
    ("tailspiral", 0.93, 0.55, 0.06, ORANGE),
    ("tailspiral", 0.09, 0.84, 0.05, ORANGE),
    ("question", 0.57, 0.20, 0.045, WHITE),
]


class PaintStyle:
    def __init__(self, w: int, h: int, fps: float = 24, seed: int = 11):
        self.w, self.h, self.fps = w, h, fps
        self.u = unit(w, h)
        self.grain = Grain(h, w, seed=seed, strength=0.25)

    def _doodle(self, cv: Canvas, kind: str, c, r: float, color, rng) -> None:
        """Draw one wall doodle of size r centred on c."""
        u = self.u
        th = 5 * u
        j = lambda n: rng.normal(0, 0.8 * u, (n, 2))  # noqa: E731  small hand jitter
        if kind == "sunburst":
            for a in np.linspace(0, 2 * np.pi, 16, endpoint=False) + rng.normal(0, 0.04, 16):
                r1 = r * rng.uniform(0.8, 1.0)
                d = np.array([np.cos(a), np.sin(a)])
                cv.line(c + d * r * 0.42, c + d * r1, color, th)
        elif kind == "zigzag":
            rot = np.array([[np.cos(-0.3), -np.sin(-0.3)], [np.sin(-0.3), np.cos(-0.3)]])
            for row in (-1, 0, 1):
                xs = np.linspace(-r, r, 8)
                ys = np.where(np.arange(8) % 2 == 0, -0.15 * r, 0.15 * r) + row * 0.38 * r
                cv.polyline(np.stack([xs, ys], 1) @ rot.T + c + j(8), color, th)
        elif kind == "spiral":
            cv.polyline(spiral_points(c, r, 2.5, rng.uniform(0, 0.3)) + j(90), color, 4.5 * u)
            cv.dot(c, 0.13 * r, color)
        elif kind == "arcs":
            for rr in (0.45, 0.72, 1.0):
                a = np.linspace(np.pi, 2 * np.pi, 30)
                pts = np.stack([c[0] + rr * r * np.cos(a), c[1] + 0.4 * r + rr * r * np.sin(a)], 1)
                cv.polyline(pts + j(30), color, th)
        elif kind == "dashes":
            for gy in range(3):
                for gx in range(4):
                    p = c + np.array([(gx - 1.5) * 0.5 * r, (gy - 1) * 0.5 * r]) + rng.normal(0, 0.8 * u, 2)
                    cv.line(p + [-0.12 * r, 0.12 * r], p + [0.12 * r, -0.12 * r], color, 4 * u)
        elif kind == "star":
            rot = rng.normal(0, 0.03)
            cv.fill(star_points(c, r, 0.45 * r, 5, rot) + j(10), color)
            cv.polyline(star_points(c, 1.18 * r, 0.56 * r, 5, rot) + j(10), LIGHT_BLUE, 3 * u, True)
            cv.polyline(star_points(c, 1.36 * r, 0.66 * r, 5, rot) + j(10), LIGHT_BLUE, 3 * u, True)
        elif kind == "tailspiral":
            sp = spiral_points(c, r, 1.75, 0)[::-1]  # outside in, then a wavy tail
            end = sp[0]
            ty = np.linspace(0, 1.6 * r, 20)
            tail = np.stack([end[0] + 0.15 * r * np.sin(ty / r * 5), end[1] + ty], 1)
            cv.polyline(np.vstack([tail[::-1], sp]) + j(110), color, th)
        elif kind == "question":
            a = np.linspace(np.pi * 1.1, np.pi * 2.6, 24)
            hook = np.stack([c[0] + 0.45 * r * np.cos(a), c[1] - 0.4 * r + 0.45 * r * np.sin(a)], 1)
            stem = np.array([[c[0], c[1] + 0.3 * r]])
            cv.polyline(np.vstack([hook, stem]) + j(25), color, th)
            cv.dot(c + [0, 0.72 * r], 0.12 * r, color)

    def draw(self, i: int, mask_half: np.ndarray, view=None) -> Canvas:
        """Doodles for frame i. `view` (photo mode only) pins wall doodles to the moving 3D wall."""
        cv = Canvas(self.h, self.w)
        u, boil, t = self.u, i // 2, i / self.fps
        rng = np.random.default_rng(2000 + boil)  # new shapes every 2 frames: the "boiling" look
        short = min(self.w, self.h)

        for n, (kind, nx, ny, size, color) in enumerate(WALL):
            anchor = np.array([nx * self.w, ny * self.h], np.float32)
            scale = 1.0
            if view is not None:  # photo mode: stick the doodle to the wall at its depth
                d = view.bg_depth(anchor)
                anchor, scale = view.project(anchor, d), view.scale(d)
            c = anchor + [0, 3 * u * np.sin(2 * np.pi * 0.5 * t + n)]
            self._doodle(cv, kind, c, size * short * scale, color, rng)

        # One white wavy outline around the whole group: blurred hard so people merge into one blob.
        if mask_half.max() > 127:
            k = mask_half.shape[1] / 640
            strokes = outline_strokes(distance_outside(mask_half), 26 * k, 16 * k, 0.4, 0.15, (self.w, self.h),
                                      smooth=15, step=8 * u, amp=5 * u, waves=5 + (boil // 6) % 3,
                                      phase=0.4 * boil + rng.normal(0, 0.1), rng=rng, jitter=1.0 * u)
            for pts, closed in strokes:
                cv.polyline(pts + [3 * u, 4 * u], SHADOW, 17 * u, closed)
            for pts, closed in strokes:
                cv.polyline(pts, WHITE, 12 * u, closed)

        cv.a = self.grain.apply(cv.a, boil)
        return cv
