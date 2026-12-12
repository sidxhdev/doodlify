"""Paint style: a thick white wavy outline around the group, plus bright painted wall doodles."""
from __future__ import annotations

import numpy as np

from ..helpers import MARKER, Brush, Canvas, Grain, distance_outside, outline_strokes, spiral_points, star_points
from .base import VERSIONS, Doodle, Mark, Style, circle_points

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

OUTLINE = Brush(taper=0.45, overshoot=0.6, pressure=0.1)  # the thick white line around the group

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


class PaintStyle(Style):
    SEED = 11

    def __init__(self, w: int, h: int, fps: float = 24, seed: int | None = None, **opts):
        super().__init__(w, h, fps, seed, **opts)
        self.grain = Grain(h, w, seed=self.seed, strength=0.25)
        short = min(w, h)
        self.wall = [(Doodle([self._marks(kind, size * short, color, self.rng(n, v)) for v in range(VERSIONS)]),
                      nx, ny) for n, (kind, nx, ny, size, color) in enumerate(WALL)]

    def _marks(self, kind: str, r: float, color, rng) -> list[Mark]:
        """One wall doodle of size r around (0, 0)."""
        u = self.u
        th = 6 * u
        j = lambda n: rng.normal(0, 0.8 * u, (n, 2))  # noqa: E731  small hand jitter
        marks: list[Mark] = []

        def line(pts, width=th, closed=False, col=color):
            marks.append(Mark(np.asarray(pts, np.float32), col, width, closed, MARKER, seed=int(rng.integers(2**31))))

        def dot(c, rad):
            marks.append(Mark(circle_points(rad) + np.float32(c), color))

        c = np.zeros(2, np.float32)
        if kind == "sunburst":
            for a in np.linspace(0, 2 * np.pi, 16, endpoint=False) + rng.normal(0, 0.04, 16):
                r1 = r * rng.uniform(0.8, 1.0)
                d = np.array([np.cos(a), np.sin(a)])
                line([d * r * 0.42, d * r1])
        elif kind == "zigzag":
            rot = np.array([[np.cos(-0.3), -np.sin(-0.3)], [np.sin(-0.3), np.cos(-0.3)]])
            for row in (-1, 0, 1):
                xs = np.linspace(-r, r, 8)
                ys = np.where(np.arange(8) % 2 == 0, -0.15 * r, 0.15 * r) + row * 0.38 * r
                line(np.stack([xs, ys], 1) @ rot.T + j(8))
        elif kind == "spiral":
            line(spiral_points(c, r, 2.5, rng.uniform(0, 0.3)) + j(90), 5.5 * u)
            dot(c, 0.13 * r)
        elif kind == "arcs":
            for rr in (0.45, 0.72, 1.0):
                a = np.linspace(np.pi, 2 * np.pi, 30)
                line(np.stack([rr * r * np.cos(a), 0.4 * r + rr * r * np.sin(a)], 1) + j(30))
        elif kind == "dashes":
            for gy in range(3):
                for gx in range(4):
                    p = np.array([(gx - 1.5) * 0.5 * r, (gy - 1) * 0.5 * r]) + rng.normal(0, 0.8 * u, 2)
                    line([p + [-0.12 * r, 0.12 * r], p + [0.12 * r, -0.12 * r]], 5 * u)
        elif kind == "star":
            rot = rng.normal(0, 0.03)
            marks.append(Mark(star_points(c, r, 0.45 * r, 5, rot) + j(10), color))
            line(star_points(c, 1.18 * r, 0.56 * r, 5, rot) + j(10), 3.5 * u, True, LIGHT_BLUE)
            line(star_points(c, 1.36 * r, 0.66 * r, 5, rot) + j(10), 3.5 * u, True, LIGHT_BLUE)
        elif kind == "tailspiral":
            sp = spiral_points(c, r, 1.75, 0)[::-1]  # outside in, then a wavy tail
            end = sp[0]
            ty = np.linspace(0, 1.6 * r, 20)
            tail = np.stack([end[0] + 0.15 * r * np.sin(ty / r * 5), end[1] + ty], 1)
            line(np.vstack([tail[::-1], sp]) + j(110))
        elif kind == "question":
            a = np.linspace(np.pi * 1.1, np.pi * 2.6, 24)
            hook = np.stack([0.45 * r * np.cos(a), -0.4 * r + 0.45 * r * np.sin(a)], 1)
            line(np.vstack([hook, [[0, 0.3 * r]]]) + j(25))
            dot([0, 0.72 * r], 0.12 * r)
        return marks

    def draw(self, i: int, mask_half: np.ndarray, view=None, people=None, **_) -> Canvas:  # noqa: ARG002
        """Doodles for frame i. `view` (photo mode only) pins wall doodles to the moving 3D wall."""
        cv = Canvas(self.h, self.w)
        u, v, t = self.u, self.version(i), i / self.fps

        for n, (doodle, nx, ny) in enumerate(self.wall):
            anchor = np.array([nx * self.w, ny * self.h], np.float32)
            scale = 1.0
            if view is not None:  # photo mode: stick the doodle to the wall at its depth
                d = view.bg_depth(anchor)
                anchor, scale = view.project(anchor, d), view.scale(d)
            c = anchor + [0, 3 * u * np.sin(2 * np.pi * 0.5 * t + n)]
            doodle.draw(cv, v, c, scale, 0.0, self.reveal(i, 1 + n))

        # One white wavy outline around the whole group: blurred hard so people merge into one blob.
        if mask_half.max() > 127:
            k = mask_half.shape[1] / 640
            rng = self.rng(100, v)
            strokes = outline_strokes(distance_outside(mask_half), 26 * k, 16 * k, 0.4, 0.15, (self.w, self.h),
                                      smooth=15, step=8 * u, amp=5 * u, waves=6, phase=0.35 * v + rng.normal(0, 0.1),
                                      rng=rng, jitter=1.0 * u)
            hand = [int(x) for x in rng.integers(0, 2**31, len(strokes))]  # shadow and line drawn the same way
            drawn = self.reveal(i, 0)
            for (pts, closed), seed in zip(strokes, hand, strict=True):
                cv.stroke(pts + [3 * u, 4 * u], SHADOW, 17 * u, closed, OUTLINE, np.random.default_rng(seed), drawn)
            for (pts, closed), seed in zip(strokes, hand, strict=True):
                cv.stroke(pts, WHITE, 12 * u, closed, OUTLINE, np.random.default_rng(seed), drawn)

        cv.a = self.grain.apply(cv.a, v)
        return cv
