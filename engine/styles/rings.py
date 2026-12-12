"""Rings style: three wobbly hand-drawn yellow rings around the head, running past the frame edges and
slowly breathing, with rough stamped red stars between them. Everything is behind the person.

Reference images: (none given yet; add the file names here)
"""
from __future__ import annotations

import numpy as np

from ..helpers import CRAYON, Brush, Canvas, Grain, distance_outside
from .base import HeadTracker, Mark, Style, draw_marks
from .shapes import ring, smooth_noise, star

YELLOW = (45, 220, 255)  # BGR
RED = (40, 35, 215)
STAMP = Brush(texture="crayon", taper=0.85, overshoot=0.0, pressure=0.25)  # rough edge for the stamped stars
RINGS = (1.9, 3.1, 4.4)  # ring sizes, in head radii (squeezed for close-ups, see _sizes)


class RingsStyle(Style):
    SEED = 41
    NEEDS_PEOPLE = True

    def __init__(self, w: int, h: int, fps: float = 24, seed: int | None = None, **opts):
        super().__init__(w, h, fps, seed, **opts)
        self.grain = Grain(h, w, seed=self.seed, strength=0.35)
        self.head = HeadTracker(keep=0.8)
        rng = self.rng(0)
        self.offsets = rng.normal(0, 0.06, (len(RINGS), 2))  # each ring a little off-centre
        self.phases = rng.uniform(0, 2 * np.pi, len(RINGS))
        self.stars = None

    def _sizes(self) -> list[float]:
        """Ring radii in pixels: around the head, the outer one running past the frame edges."""
        hr = self.head.radius
        inner = 1.75 * hr if 1.9 * hr > 0.45 * min(self.w, self.h) else RINGS[0] * hr
        outer = float(np.clip(RINGS[2] * hr, inner * 1.7, 0.8 * max(self.w, self.h)))
        return [inner, (inner + outer) / 2, outer]

    def _setup(self, dist: np.ndarray) -> None:
        """Stars at random spots between the rings: inside the frame, off the person and the face."""
        rng, u = self.rng(1), self.u
        c, hr = self.head.center, self.head.radius
        sc = self.w / dist.shape[1]
        want = int(np.clip(self.count(rng.integers(4, 7)), 2, 9))
        sizes = [1.25 * hr, *self._sizes()]
        self.stars = []
        tries = 0
        while len(self.stars) < want and tries < 400:
            tries += 1
            k = int(rng.integers(0, len(sizes) - 1))
            lo, hi = sizes[k], sizes[k + 1]
            rad = rng.uniform(lo + 0.25 * (hi - lo), hi - 0.25 * (hi - lo))
            a = rng.uniform(0, 2 * np.pi)
            p = c + rad * np.float32([np.cos(a), np.sin(a)])
            r = float(np.clip(0.28 * (hi - lo), 14 * u, 46 * u))
            if not (r <= p[0] <= self.w - r and r <= p[1] <= self.h - r):
                continue
            if dist[int(p[1] / sc), int(p[0] / sc)] * sc < r + 8 * u:
                continue
            if any(np.linalg.norm(p - c - q) < r + s + 10 * u for q, s, _ in self.stars):
                continue

            def make(rng, r=r):
                pts = star(r, 5, 0.46, rng.uniform(-0.3, 0.3)) + smooth_noise(rng, 10, 0.03 * r)
                return [Mark(pts, RED), Mark(pts, RED, 0.18 * r, True, STAMP, seed=int(rng.integers(2**31)))]
            self.stars.append((p.astype(np.float32) - c, r, self.doodles(make, 100 + len(self.stars))))  # kept relative to the head

    def draw(self, i: int, mask_half: np.ndarray, view=None, people=None, **_) -> Canvas:  # noqa: ARG002
        cv = Canvas(self.h, self.w)
        if not self.head.update(people, mask_half, (self.w, self.h)):
            return cv
        if self.stars is None:
            self._setup(distance_outside(mask_half))
        u, v, t = self.u, self.version(i), i / self.fps
        c, hr = self.head.center, self.head.radius
        for k, size in enumerate(self._sizes()):  # big rings are drawn live (sprites this size would cost memory)
            breathe = 1 + 0.035 * np.sin(2 * np.pi * 0.22 * t + self.phases[k])
            rng = self.rng(200 + k, v)
            pts = ring(size * breathe, rng, wobble=0.035)
            centre = c + self.offsets[k] * hr
            draw_marks(cv, [Mark(pts, YELLOW, (10 - k) * u, True, CRAYON, seed=int(rng.integers(2**31)))], centre,
                       progress=self.reveal(i, 3 * k))
        items = [{"doodle": d, "pos": c + p, "rot": 0.0, "phase": n * 1.3,
                  "start": 8 + n} for n, (p, _, d) in enumerate(self.stars)]
        self.draw_items(cv, items, i, pulse=0.07, spin=0.1)
        cv.a = self.grain.apply(cv.a, v)
        return cv
