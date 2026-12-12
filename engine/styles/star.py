"""Star style: one giant flat yellow star behind the head and a shoulder, plus smaller stars, red sparkles
and yellow dots around the frame. Everything is behind the person.

The big star follows the head (smoothed). Its yellow fill sits a few pixels off its red outline,
like a print that is slightly off-register.

Reference images: (none given yet; add the file names here)
"""
from __future__ import annotations

import numpy as np

from ..helpers import CRAYON, Canvas, Grain, distance_outside
from .base import HeadTracker, Mark, Style, circle_points
from .shapes import scatter, smooth_noise, sparkle, star

YELLOW = (40, 215, 255)  # BGR
RED = (45, 40, 220)


class StarStyle(Style):
    SEED = 31
    NEEDS_PEOPLE = True

    def __init__(self, w: int, h: int, fps: float = 24, seed: int | None = None, **opts):
        super().__init__(w, h, fps, seed, **opts)
        self.grain = Grain(h, w, seed=self.seed, strength=0.3)
        self.head = HeadTracker()
        rng = self.rng(0)
        self.side = 1 if rng.uniform() < 0.5 else -1  # which shoulder the big star sits behind
        self.big = None
        self.items = None

    def _star(self, r: float, line: float):
        """Marks for a flat yellow star with an off-register red outline."""
        u = self.u

        def make(rng):
            pts = star(r, 5, 0.47, rng.normal(0, 0.04)) + smooth_noise(rng, 10, 0.015 * r)
            shift = np.float32([5, 4]) * u * (0.6 + 0.4 * min(1.0, r / (120 * u)))
            return [Mark(pts + shift, YELLOW), Mark(pts, RED, line, True, CRAYON, seed=int(rng.integers(2**31)))]
        return make

    def _setup(self, dist: np.ndarray, big_c: np.ndarray, big_r: float) -> None:
        u, short = self.u, min(self.w, self.h)
        rng = self.rng(1)
        kinds = (["star"] * self.count(5) + ["sparkle"] * self.count(4) + ["dot"] * self.count(6))
        radii = [short * (rng.uniform(0.05, 0.08) if k == "star" else rng.uniform(0.035, 0.055) if k == "sparkle"
                          else rng.uniform(0.008, 0.014)) for k in kinds]
        head = (self.head.center, self.head.radius * 1.2)
        spots = scatter(dist, (self.w, self.h), [r * 1.25 for r in radii], rng, gap=12 * u,
                        avoid=[(big_c, big_r * 0.95), head])
        self.items = []
        for n, (kind, r, pos) in enumerate(zip(kinds, radii, spots, strict=True)):
            if kind == "star":
                make = self._star(r, 3 * u)
            elif kind == "sparkle":
                def make(rng, r=r):
                    return [Mark(sparkle(r, 0.32) + smooth_noise(rng, 64, 0.01 * r), RED, 3 * u, True, CRAYON,
                                 seed=int(rng.integers(2**31)))]
            else:
                def make(rng, r=r):
                    return [Mark(circle_points(r, 16) + smooth_noise(rng, 16, 0.05 * r), YELLOW)]
            self.items.append({"doodle": self.doodles(make, 10 + n), "pos": pos, "rot": rng.uniform(-0.4, 0.4),
                               "phase": rng.uniform(0, 6.3)})

    def draw(self, i: int, mask_half: np.ndarray, view=None, people=None, **_) -> Canvas:  # noqa: ARG002
        cv = Canvas(self.h, self.w)
        if not self.head.update(people, mask_half, (self.w, self.h)):
            return cv
        t = i / self.fps
        big_r = 2.6 * self.head.radius
        big_c = self.head.center + np.float32([self.side * 0.55 * big_r, 0.3 * big_r])
        if self.big is None:
            self.big_ref = big_r
            self.big = self.doodles(self._star(big_r, 4.5 * self.u), 1000)
        if self.items is None:
            self._setup(distance_outside(mask_half), big_c, big_r)
        self.draw_items(cv, self.items, i)
        scale = big_r / self.big_ref * (1 + 0.03 * np.sin(2 * np.pi * 0.35 * t))
        rot = 0.12 * self.side + 0.04 * np.sin(2 * np.pi * 0.25 * t)
        self.big.draw(cv, self.version(i), big_c, scale, rot, self.reveal(i, 0))
        cv.a = self.grain.apply(cv.a, self.version(i))
        return cv
