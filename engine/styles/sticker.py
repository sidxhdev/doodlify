"""Sticker style: a flat pink paper cutout around the person, cut with scissors (straight-ish facets) and
edged with a thin black line, slightly offset from the true outline. Scattered pale-yellow outline doodles
around it: plus signs, crosses, asterisks, small hearts, exclamation marks and tiny smiles.
Everything is behind the person.

The cutout's corners sit at fixed distances along the outline from its top, so they slide with the person
instead of jumping from frame to frame. Each hand-drawn version nudges the corners a little (the boil).

Reference images: (none given yet; add the file names here)
"""
from __future__ import annotations

import cv2
import numpy as np

from ..helpers import Brush, Canvas, Grain, distance_outside, mask_contours, smooth_closed, split_at_border
from .base import VERSIONS, Mark, Style, circle_points
from .shapes import asterisk, cross, exclamation, heart, plus, scatter, smile, smooth_noise

PINK = (190, 135, 255)   # BGR
EDGE = (35, 28, 30)
PALE_YELLOW = (150, 236, 255)
CUT = Brush(taper=0.7, overshoot=0.2, pressure=0.08)  # a fine pen line along the scissor cut
DOODLE = Brush(texture="crayon", taper=0.45, overshoot=0.5, pressure=0.12)
KINDS = ("plus", "cross", "asterisk", "heart", "exclamation", "smile")
MAX_CORNERS = 600


class StickerStyle(Style):
    SEED = 61

    def __init__(self, w: int, h: int, fps: float = 24, seed: int | None = None, **opts):
        super().__init__(w, h, fps, seed, **opts)
        self.grain = Grain(h, w, seed=self.seed, strength=0.25)
        rng = self.rng(0)
        u = self.u
        # Facet lengths and per-version corner nudges, fixed per corner number so they do not flicker.
        self.facets = rng.uniform(0.6, 1.4, MAX_CORNERS) * 46 * u
        self.nudge = rng.normal(0, 2.2 * u, (VERSIONS, MAX_CORNERS, 2)).astype(np.float32)
        side = 1 if rng.uniform() < 0.5 else -1
        self.offset = np.float32([side * 7 * u, -5 * u])  # the cutout sits a little off the person
        self.items = None

    # The cutout -------------------------------------------------------------------------------
    def _outlines(self, dist: np.ndarray) -> list[np.ndarray]:
        """The grown person outline(s), smoothed, in frame pixels."""
        k = dist.shape[1] / 640
        blob = cv2.GaussianBlur((dist <= 15 * k).astype(np.float32), (0, 0), 6 * k) > 0.35
        sc = self.w / dist.shape[1]
        return [smooth_closed(c * sc, 9) for c in mask_contours(blob, 0.08)]

    def _facets(self, outline: np.ndarray, v: int) -> np.ndarray:
        """Corners along the outline at seeded spacing, starting straight above its middle."""
        mid = outline.mean(0)
        ang = np.arctan2(outline[:, 1] - mid[1], outline[:, 0] - mid[0])
        start = int(np.argmin(np.abs(np.angle(np.exp(1j * (ang + np.pi / 2))))))
        p = np.roll(outline, -start, 0)
        area = float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))
        if area < 0:  # always walk the same way round
            p = np.vstack([p[:1], p[1:][::-1]])
        loop = np.vstack([p, p[:1]])
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))])
        total = s[-1]
        stops = np.cumsum(np.concatenate([[0], self.facets]))
        # Corners at fixed distances; the last facet closes the loop. When the outline grows, only a
        # corner near the start appears or goes, instead of every corner sliding.
        n = int(np.clip(np.searchsorted(stops, total - 0.5 * self.facets.mean()), 6, MAX_CORNERS))
        if stops[n - 1] < total:
            at = stops[:n]
        else:  # a tiny outline: just 6 even facets
            at = total * np.arange(n) / n
        corners = np.stack([np.interp(at, s, loop[:, 0]), np.interp(at, s, loop[:, 1])], 1).astype(np.float32)
        return corners + self.nudge[v, :n]

    def _cutout(self, cv: Canvas, dist: np.ndarray, v: int, progress: float) -> None:
        if progress <= 0:
            return
        rng = self.rng(500, v)
        for outline in self._outlines(dist):
            if len(outline) < 12:
                continue
            corners = self._facets(outline, v) + self.offset
            if progress < 1:  # draw-on: the cutout grows out of the person
                mid = outline.mean(0)
                corners = mid + (corners - mid) * (0.6 + 0.4 * progress)
            cv.fill(corners, PINK)
            for part, closed in split_at_border(corners, self.w, self.h, 1.5):
                cv.stroke(part, EDGE, 2.6 * self.u, closed, CUT, rng)

    # The doodles ------------------------------------------------------------------------------
    def _doodle(self, kind: str, r: float):
        u = self.u
        line = float(np.clip(0.16 * r, 3.0 * u, 6.0 * u))

        def make(rng):
            seed = int(rng.integers(2**31))
            marks = []

            def lines(parts):
                for n, p in enumerate(parts):
                    p = np.asarray(p, np.float32)
                    dense = np.stack([np.interp(np.linspace(0, len(p) - 1, max(8, 3 * len(p))), np.arange(len(p)),
                                                p[:, j]) for j in range(2)], 1)
                    marks.append(Mark(dense + smooth_noise(rng, len(dense), 0.02 * r, False), PALE_YELLOW, line,
                                      False, DOODLE, seed=seed + n))

            def dots(centres, size):
                for c in centres:
                    marks.append(Mark(circle_points(size, 14) + c + smooth_noise(rng, 14, 0.06 * size), PALE_YELLOW))

            if kind == "plus":
                lines(plus(r))
            elif kind == "cross":
                lines(cross(0.85 * r))
            elif kind == "asterisk":
                lines(asterisk(r))
            elif kind == "heart":
                pts = heart(r) + smooth_noise(rng, 48, 0.025 * r)
                marks.append(Mark(pts, PALE_YELLOW, line, True, DOODLE, seed=seed))
            elif kind == "exclamation":
                parts, dot = exclamation(r)
                lines(parts)
                dots([dot], 0.9 * line)
            else:
                parts, eyes = smile(r)
                pts = circle_points(r, 40) + smooth_noise(rng, 40, 0.03 * r)
                marks.append(Mark(pts, PALE_YELLOW, line, True, DOODLE, seed=seed))
                lines(parts)
                dots(eyes, 0.8 * line)
            return marks
        return make

    def _setup(self, dist: np.ndarray) -> None:
        rng, u, short = self.rng(1), self.u, min(self.w, self.h)
        n = self.count(14)
        kinds = [KINDS[k % len(KINDS)] for k in rng.permutation(max(n, len(KINDS)))][:n]
        radii = [short * rng.uniform(0.028, 0.048) for _ in kinds]
        k = self.w / dist.shape[1]
        spots = scatter(dist, (self.w, self.h), [1.3 * r for r in radii], rng, gap=30 * k + 16 * u + 7 * u)
        self.items = [{"doodle": self.doodles(self._doodle(kind, r), 10 + m), "pos": pos,
                       "rot": rng.uniform(-0.5, 0.5), "phase": rng.uniform(0, 6.3), "start": 4 + 0.6 * m}
                      for m, (kind, r, pos) in enumerate(zip(kinds, radii, spots, strict=True))]

    def draw(self, i: int, mask_half: np.ndarray, view=None, people=None, **_) -> Canvas:  # noqa: ARG002
        cv = Canvas(self.h, self.w)
        if (mask_half > 127).sum() < 50:
            return cv
        dist = distance_outside(mask_half)
        if self.items is None:
            self._setup(dist)
        v = self.version(i)
        self.draw_items(cv, self.items, i, pulse=0.07, spin=0.12)
        cv.a = self.grain.apply(cv.a, v)
        self._cutout(cv, dist, v, self.reveal(i, 0))  # paper: no crayon grain
        return cv
