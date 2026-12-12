"""Aura style: a layered halo hugging the person, a lime wavy line and lime rays from the head, and
(with face landmarks) pink heart sunglasses IN FRONT on the eyes.

The halo bands, inside to outside: a white edge, a pink band with red halftone dots, a band with a fine
red grid, a red and white diagonal candy-stripe band, and an outer white edge. Each band is the person
shape grown outward with wavy edges that wobble with the boil (every 2 frames at the default speed).
Everything except the sunglasses is behind the person.

Reference images: (none given yet; add the file names here)
"""
from __future__ import annotations

import cv2
import numpy as np

from ..helpers import CRAYON, Canvas, Grain, distance_outside, outline_strokes
from .base import VERSIONS, WHITE, HeadTracker, Smooth, Style
from .shapes import heart, smooth_noise

# BGR
PINK = (185, 130, 255)
RED = (50, 40, 225)
GRID_BG = (238, 228, 255)
LIME = (40, 240, 170)
GLASSES = (170, 90, 250)
BANDS = np.float32([0.07, 0.36, 0.56, 0.86, 0.95])  # outer edge of each band, in halo widths


class AuraStyle(Style):
    SEED = 103
    NEEDS_PEOPLE = True

    def __init__(self, w: int, h: int, fps: float = 24, seed: int | None = None, **opts):
        super().__init__(w, h, fps, seed, **opts)
        self.grain = Grain(h, w, seed=self.seed, strength=0.3)
        self.head = HeadTracker(keep=0.85)
        self.hw, self.hh = w // 2, h // 2
        rng = self.rng(0)
        # A smooth wobble field per version, -1..1, for the wavy band edges.
        self.wobble = []
        for _ in range(VERSIONS):
            small = rng.normal(0, 1, (max(4, self.hh // 14), max(4, self.hw // 14))).astype(np.float32)
            f = cv2.resize(small, (self.hw, self.hh), interpolation=cv2.INTER_CUBIC)
            self.wobble.append(f / (np.abs(f).max() + 1e-6))
        yy, xx = np.mgrid[0:self.hh, 0:self.hw].astype(np.float32)
        self.xx, self.yy = xx, yy
        self.rays = None
        self.smooth: dict[tuple[int, int], Smooth] = {}

    # The halo ------------------------------------------------------------------------------------
    def _halo(self, cv: Canvas, dist: np.ndarray, v: int, grow: float) -> float:
        """Paint the halo; returns its width in half-size pixels."""
        sc = self.w / self.hw
        width = float(np.clip(1.15 * self.head.radius / sc, 0.05 * min(self.hw, self.hh), 0.22 * min(self.hw, self.hh)))
        width *= grow
        d = dist + self.wobble[v] * 0.12 * width
        t = d / max(width, 1e-3)  # 0 at the person, 1 at the outer edge of the halo
        band = np.searchsorted(BANDS, t)  # 0..4 inside the halo, 5 outside
        x, y = self.xx, self.yy
        k = self.hw / 640

        col = np.empty((self.hh, self.hw, 3), np.uint8)
        col[:] = WHITE
        # Pink with red halftone dots that grow towards the outside of the band.
        sp = 7 * k + 2
        gx, gy = (x + y) / (sp * 1.414), (x - y) / (sp * 1.414)
        dd = np.hypot(gx - np.round(gx), gy - np.round(gy))
        fill = np.clip((t - BANDS[0]) / (BANDS[1] - BANDS[0]), 0, 1)
        sel = band == 1
        col[sel] = PINK
        col[sel & (dd < 0.12 + 0.3 * fill)] = RED
        # A fine red grid.
        sel = band == 2
        g = 5 * k + 2
        col[sel] = GRID_BG
        col[sel & ((np.mod(x, g) < 1) | (np.mod(y, g) < 1))] = RED
        # Diagonal candy stripes.
        sel = band == 3
        col[sel & (np.mod(x + y, 10 * k + 4) < 5 * k + 2)] = RED

        a = (band <= 4).astype(np.float32)
        a = cv2.GaussianBlur(a, (0, 0), 0.6)
        cv.col = cv2.resize(col, (self.w, self.h), interpolation=cv2.INTER_LINEAR)
        cv.a = (np.clip(cv2.resize(a, (self.w, self.h), interpolation=cv2.INTER_LINEAR), 0, 1) * 255).astype(np.uint8)
        return width

    # Lime line and rays -----------------------------------------------------------------------------
    def _lime(self, cv: Canvas, dist: np.ndarray, width: float, v: int, i: int) -> None:
        u, k = self.u, self.hw / 640
        rng = self.rng(300, v)
        progress = self.reveal(i, 4)
        for pts, closed in outline_strokes(dist, width + 14 * k, 8 * k, 0.45, 0.1, (self.w, self.h), smooth=9,
                                           step=6 * u, amp=5 * u, waves=int(rng.integers(16, 22)),
                                           phase=rng.uniform(0, 6.3), rng=rng, jitter=0.6 * u):
            cv.stroke(pts, LIME, 6 * u, closed, CRAYON, rng, progress)
        if self.rays is None:
            r0 = self.rng(1)
            n = self.count(7)
            self.rays = [(-np.pi / 2 + a + r0.normal(0, 0.06), r0.uniform(0.5, 0.85)) for a in np.linspace(-1.25, 1.25, n)]
        c, hr = self.head.center, self.head.radius
        sc = self.w / self.hw
        for n, (ang, ln) in enumerate(self.rays):
            step = np.float32([np.cos(ang), np.sin(ang)])
            start = None
            for s in np.arange(0.6 * hr, 4 * hr, 3 * sc):  # walk out past the halo and the lime line
                p = c + step * s
                px, py = int(p[0] / sc), int(p[1] / sc)
                if not (0 <= px < self.hw and 0 <= py < self.hh):
                    break
                if dist[py, px] > width + 26 * k:
                    start = p
                    break
            if start is None:
                continue
            end = start + step * ln * hr
            line = np.linspace(start, end, 8) + smooth_noise(self.rng(310 + n, v), 8, 0.8 * u, closed=False)
            cv.stroke(line.astype(np.float32), LIME, 7.5 * u, False, CRAYON, rng, self.reveal(i, 6 + n))

    # Sunglasses (front) ----------------------------------------------------------------------------
    def _glasses(self, front: Canvas, people, v: int, i: int) -> None:
        u = self.u
        progress = self.reveal(i, 10)
        if progress <= 0:
            return
        for p, person in enumerate(people or []):
            if person.eyes is None:
                continue
            centres = []
            for side, outline in enumerate(person.eyes):
                o = np.asarray(outline, np.float64)
                corners = self.smooth.setdefault((p, side), Smooth(0.6))(np.stack([o[0], o[8]]))
                centres.append((corners.mean(0), float(np.linalg.norm(corners[0] - corners[1]))))
            (ca, la), (cb, lb) = centres
            axis = cb - ca
            ang = float(np.arctan2(axis[1], axis[0]))
            rot = np.float32([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]])
            size = 0.95 * max(la, lb) * (0.4 + 0.6 * progress)
            rng = self.rng(800 + p, v)
            edge = max(2.5 * u, 0.09 * size)
            for c in (ca, cb):
                pts = (heart(size) + smooth_noise(rng, 48, 0.015 * size)) @ rot.T + c + rot @ np.float32([0, 0.1 * size])
                front.fill(pts.astype(np.float32), GLASSES)
                front.stroke(pts.astype(np.float32), WHITE, edge, True, CRAYON, rng)
                glint = np.float32([[-0.55, -0.35], [-0.3, -0.55]]) * size @ rot.T + c
                front.stroke(glint, WHITE, 0.8 * edge, False, CRAYON, rng)
            # The bridge between the lenses.
            half = 0.5 * float(np.linalg.norm(axis)) - 0.8 * size  # from the inner edge of one lens to the other
            if half > 0:
                s = np.linspace(-1, 1, 9)
                local = np.stack([half * s, -0.3 * size - 0.12 * size * (1 - s ** 2)], 1)
                bridge = local @ rot.T + (ca + cb) / 2
                front.stroke(bridge.astype(np.float32), WHITE, edge, False, CRAYON, rng)

    def draw(self, i: int, mask_half: np.ndarray, view=None, people=None, **_) -> Canvas:  # noqa: ARG002
        cv = Canvas(self.h, self.w)
        if not self.head.update(people, mask_half, (self.w, self.h)):
            return cv
        v = self.version(i)
        dist = distance_outside(mask_half)
        grow = self.reveal(i, 0)
        if grow > 0:
            width = self._halo(cv, dist, v, grow)
            self._lime(cv, dist, width, v, i)
        cv.a = self.grain.apply(cv.a, v) if grow > 0 else cv.a
        if people and any(p.eyes is not None for p in people):
            cv.front = Canvas(self.h, self.w)
            self._glasses(cv.front, people, v, i)
        return cv
