"""Spirals style: the background filled with yellow crayon spirals of different sizes and directions,
a wavy yellow aura line hugging the head and shoulders, and a few small stars and circles.
Everything is behind the person.

Reference images: (none given yet; add the file names here)
"""
from __future__ import annotations

import numpy as np

from ..helpers import CRAYON, Canvas, Grain, distance_outside, outline_strokes
from .base import HeadTracker, Mark, Style
from .shapes import circle, runs, scatter, smooth_noise, spiral, star

YELLOW = (40, 215, 255)  # BGR
DEEP_YELLOW = (20, 185, 250)
ORANGE = (30, 140, 255)


class SpiralsStyle(Style):
    SEED = 53
    NEEDS_PEOPLE = True

    def __init__(self, w: int, h: int, fps: float = 24, seed: int | None = None, **opts):
        super().__init__(w, h, fps, seed, **opts)
        self.grain = Grain(h, w, seed=self.seed, strength=0.35)
        self.head = HeadTracker(keep=0.8)
        self.items = None

    def _setup(self, dist: np.ndarray) -> None:
        rng, u, short = self.rng(1), self.u, min(self.w, self.h)
        n_spirals, n_small = self.count(16), self.count(5)
        radii = list(short * np.sort(rng.uniform(0.035, 0.1, n_spirals))[::-1]) + \
            list(short * rng.uniform(0.015, 0.03, n_small))
        face = (self.head.center, self.head.radius * 1.35)
        spots = scatter(dist, (self.w, self.h), radii, rng, gap=26 * u, avoid=[face], edge=0.35)
        self.items = []
        for n, (r, pos) in enumerate(zip(radii, spots, strict=True)):
            if n < n_spirals:
                cw = bool(rng.uniform() < 0.5)
                turns = rng.uniform(2.0, 3.2)

                def make(rng, r=r, cw=cw, turns=turns):
                    pts = spiral(r, turns, rng, cw) + smooth_noise(rng, 110, 0.012 * r, closed=False)
                    return [Mark(pts, YELLOW if rng.uniform() < 0.75 else DEEP_YELLOW,
                                 float(np.clip(0.09 * r, 4 * u, 9 * u)), False, CRAYON, seed=int(rng.integers(2**31)))]
            elif n % 2:
                def make(rng, r=r):
                    pts = star(r, 5, 0.45, rng.uniform(-0.3, 0.3)) + smooth_noise(rng, 10, 0.03 * r)
                    return [Mark(pts, ORANGE, 3 * u, True, CRAYON, seed=int(rng.integers(2**31)))]
            else:
                def make(rng, r=r):
                    return [Mark(circle(r, 28) + smooth_noise(rng, 28, 0.04 * r), ORANGE, 3 * u, True, CRAYON,
                                 seed=int(rng.integers(2**31)))]
            self.items.append({"doodle": self.doodles(make, 10 + n), "pos": pos, "rot": rng.uniform(0, 6.3),
                               "phase": rng.uniform(0, 6.3), "start": 4 + 0.5 * n})

    def draw(self, i: int, mask_half: np.ndarray, view=None, people=None, **_) -> Canvas:  # noqa: ARG002
        cv = Canvas(self.h, self.w)
        if not self.head.update(people, mask_half, (self.w, self.h)):
            return cv
        dist = distance_outside(mask_half)
        if self.items is None:
            self._setup(dist)
        u, v = self.u, self.version(i)
        self.draw_items(cv, self.items, i, pulse=0.05, spin=0.15)

        # The aura: a wavy line around the person, kept only around the head and shoulders.
        k = mask_half.shape[1] / 640
        rng = self.rng(300, v)
        cutoff = self.head.center[1] + 2.3 * self.head.radius
        for pts, closed in outline_strokes(dist, 16 * k, 10 * k, 0.45, 0.1, (self.w, self.h), smooth=11,
                                           step=6 * u, amp=4.5 * u, waves=int(rng.integers(14, 18)),
                                           phase=rng.uniform(0, 6.3), rng=rng, jitter=0.6 * u):
            for part in runs(pts, pts[:, 1] < cutoff, closed):
                cv.stroke(part, YELLOW, 8 * u, False, CRAYON, rng, self.reveal(i, 0))
        cv.a = self.grain.apply(cv.a, v)
        return cv
