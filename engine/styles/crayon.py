"""Crayon style: three coloured outlines around the person, plus stars, sparkles and dots."""
from __future__ import annotations

import numpy as np

from ..helpers import Canvas, Grain, distance_outside, outline_strokes, star_points, unit

YELLOW = (40, 225, 255)  # colours are BGR
PINK = (190, 110, 255)
ORANGE = (20, 140, 255)
STAR_FILL = (0, 215, 255)
STAR_HATCH = (0, 150, 235)
RED = (45, 40, 225)
DOT = (0, 150, 255)

# (distance from the person for a 640 px wide mask, colour), from inside to outside
OUTLINES = [(13, YELLOW), (24, PINK), (35, ORANGE)]
ITEM_SIZES = {"star": (0.9, 1.2), "sparkle": (0.65, 0.85), "dot": (0.25, 0.38)}


class CrayonStyle:
    def __init__(self, w: int, h: int, fps: float = 24, seed: int = 7):
        self.w, self.h, self.fps = w, h, fps
        self.u = unit(w, h)
        self.grain = Grain(h, w, seed=seed)
        rng = np.random.default_rng(seed)
        kinds = ["star"] * 5 + ["sparkle"] * 4 + ["dot"] * 3
        rng.shuffle(kinds)
        self.items = [{
            "kind": kind,
            "angle": -np.pi / 2 + (i + rng.uniform(-0.3, 0.3)) * 2 * np.pi / len(kinds),
            "reach": rng.uniform(0.0, 1.0),
            "size": rng.uniform(*ITEM_SIZES[kind]),
            "phase": rng.uniform(0, 2 * np.pi),
            "pos": None,  # smoothed position on screen
        } for i, kind in enumerate(kinds)]
        self.track = None  # smoothed (centre x, centre y, half width, half height)

    def _update_track(self, mask_half: np.ndarray) -> bool:
        ys, xs = np.nonzero(mask_half > 127)
        if len(xs) < 50:
            return False
        sc = self.w / mask_half.shape[1]
        x0, x1 = np.percentile(xs, [3, 97]) * sc
        y0, y1 = np.percentile(ys, [3, 97]) * sc
        cur = np.array([(x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2])
        self.track = cur if self.track is None else 0.5 * self.track + 0.5 * cur
        return True

    def _place(self, it: dict, dist: np.ndarray, base_r: float):
        """Walk out from the person's centre in the item's direction until past the outlines.

        Returns the screen position, or None when that spot would be off-screen.
        """
        h2, w2 = dist.shape
        sc = self.w / w2
        r_half = base_r * it["size"] * 1.25 / sc
        target = (48 + 38 * it["reach"]) * (w2 / 640) + r_half
        start = self.track[:2] / sc
        step = np.array([np.cos(it["angle"]), np.sin(it["angle"])])
        for s in np.arange(0, 1.5 * max(w2, h2), 2.0):
            x, y = start + step * s
            if not (r_half <= x < w2 - r_half and r_half <= y < h2 - r_half):
                return None
            if dist[int(y), int(x)] >= target:
                return np.array([x, y]) * sc
        return None

    def _draw_item(self, cv: Canvas, kind: str, p, r: float, rot: float, rng) -> None:
        u = self.u
        if kind == "star":
            pts = star_points(p, r, r * 0.48, 5, rot) + rng.normal(0, 0.6 * u, (10, 2))
            cv.fill_hatched(pts, STAR_FILL, STAR_HATCH, 6 * u, 2 * u)
            cv.polyline(pts, RED, 3 * u, closed=True)
            outer = star_points(p, r * 1.2, r * 0.6, 5, rot + 0.03) + rng.normal(0, 0.8 * u, (10, 2))
            cv.polyline(outer, RED, 2 * u, closed=True)
        elif kind == "sparkle":
            cv.fill(star_points(p, r, r * 0.22, 4, rot) + rng.normal(0, 0.5 * u, (8, 2)), RED)
        else:
            cv.dot(p, r, DOT)

    def draw(self, i: int, mask_half: np.ndarray, view=None) -> Canvas:  # noqa: ARG002 (same API as PaintStyle)
        cv = Canvas(self.h, self.w)
        if not self._update_track(mask_half):
            return cv
        u, boil, t = self.u, i // 2, i / self.fps
        rng = np.random.default_rng(1000 + boil)  # new shapes every 2 frames: the "boiling" look
        dist = distance_outside(mask_half)
        k = mask_half.shape[1] / 640

        base_r = float(np.clip(0.08 * max(self.track[2], self.track[3]), 20 * u, 56 * u))
        for it in self.items:
            found = self._place(it, dist, base_r)
            if found is None:
                it["pos"] = None
                continue
            it["pos"] = found if it["pos"] is None else 0.6 * it["pos"] + 0.4 * found
            r = base_r * it["size"] * (1 + 0.12 * np.sin(2 * np.pi * 1.2 * t + it["phase"]))
            rot = 0.2 * np.sin(2 * np.pi * 0.6 * t + it["phase"])
            self._draw_item(cv, it["kind"], it["pos"] + rng.normal(0, 1.2 * u, 2), r, rot, rng)

        for d, color in OUTLINES:
            r = d * k
            for pts, closed in outline_strokes(dist, r, max(1.0, r * 0.5), 0.5, 0.08, (self.w, self.h),
                                               smooth=9, step=7 * u, amp=1.6 * u, waves=rng.integers(5, 9),
                                               phase=rng.uniform(0, 2 * np.pi), rng=rng, jitter=0.8 * u):
                cv.polyline(pts, color, 11 * u, closed)

        cv.a = self.grain.apply(cv.a, boil)
        return cv
