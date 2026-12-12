"""Ribbon style: one long pink crayon ribbon looping across the frame behind the person, with a few loops
and one heart-shaped loop, slowly waving. Small purple and yellow outlined stars and sparkles, and little
hearts, in the empty space around the head. Everything is behind the person.

The ribbon is drawn once per hand-drawn version and then bent a little every frame (a cheap remap of the
rows it covers), so it can wave without being redrawn.

Reference images: (none given yet; add the file names here)
"""
from __future__ import annotations

import cv2
import numpy as np

from ..helpers import CRAYON, Canvas, Grain, distance_outside
from .base import VERSIONS, HeadTracker, Mark, Style
from .shapes import heart, scatter, smooth_noise, sparkle, star

PINK = (175, 95, 250)  # BGR
PURPLE = (190, 70, 145)
YELLOW = (40, 215, 255)
SOFT_PINK = (185, 140, 255)


def heart_from_tip(r: float, n: int = 56) -> np.ndarray:
    """A heart drawn the way a hand loops it: up the right lobe, over, down the left, back to the tip.

    Starts and ends at the tip, which is at (0, 0)."""
    t = np.pi - np.linspace(0, 2 * np.pi, n)
    x = 16 * np.sin(t) ** 3
    y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    p = np.stack([x, y], 1) * r / 17
    return (p - p[0]).astype(np.float32)


class RibbonStyle(Style):
    SEED = 71
    NEEDS_PEOPLE = True

    def __init__(self, w: int, h: int, fps: float = 24, seed: int | None = None, **opts):
        super().__init__(w, h, fps, seed, **opts)
        self.grain = Grain(h, w, seed=self.seed, strength=0.35)
        self.head = HeadTracker(keep=0.85)
        self.paths = None   # one ribbon line per version
        self.cache = {}     # version -> (premultiplied colour, alpha, first row) of the drawn ribbon
        self.items = None
        self.width = 13 * self.u
        self.wave = 0.014 * h

    # The ribbon --------------------------------------------------------------------------------
    def _base(self, rng):
        w, h = self.w, self.h
        y0 = float(np.clip(self.head.center[1] + 1.4 * self.head.radius, 0.3 * h, 0.72 * h))
        slope = rng.uniform(-0.12, 0.12)
        amp, waves, ph = 0.045 * h, rng.uniform(1.1, 1.7), rng.uniform(0, 2 * np.pi)
        return lambda x: y0 + slope * (x - w / 2) + amp * np.sin(2 * np.pi * waves * x / w + ph)

    def _loops(self, dist: np.ndarray, base, r_loop: float, r_heart: float, rng) -> list[tuple[float, str, int]]:
        """Where along x the loops go (x, kind, up/down), preferring spots clear of the person."""
        w, h = self.w, self.h
        sc = w / dist.shape[1]
        n = self.count(3)
        xs = np.linspace(0.07 * w, 0.93 * w, 80)
        cands = []
        for x in xs:
            for side in (-1, 1):
                r = r_heart if side < 0 else r_loop
                y = base(x) + side * r
                if not (r < y < h - r):
                    continue
                clear = dist[int(np.clip(y / sc, 0, dist.shape[0] - 1)), int(np.clip(x / sc, 0, dist.shape[1] - 1))] * sc
                cands.append((float(x), side, clear - r))
        cands.sort(key=lambda c: -c[2] * rng.uniform(0.6, 1.0))
        picked: list[tuple[float, int]] = []
        for x, side, room in cands:
            if len(picked) == n + 1:
                break
            if room > 0 and all(abs(x - px) > 3.2 * r_heart for px, _ in picked):
                picked.append((x, side))
        while len(picked) < 2:  # a crowded frame: put loops at the sides anyway (hidden bits are behind the person)
            picked.append((0.15 * w if not picked else 0.85 * w, -1))
        # The roomiest spot above the line gets the heart; the rest are plain loops.
        heart_at = next((k for k, (_, s) in enumerate(picked) if s < 0), 0)
        return sorted((x, "heart" if k == heart_at else "loop", s) for k, (x, s) in enumerate(picked))

    def _path(self, dist: np.ndarray) -> np.ndarray:
        rng = self.rng(1)
        u, w, short = self.u, self.w, min(self.w, self.h)
        base = self._base(rng)
        r_loop, r_heart = 0.07 * short, 0.1 * short
        loops = self._loops(dist, base, r_loop, r_heart, rng)
        pts, x, step = [], -0.08 * w, 4 * u
        for lx, kind, side in loops + [(1.08 * w, "end", 1)]:
            seg = np.arange(x, lx, step)
            pts.append(np.stack([seg, base(seg)], 1))
            if kind == "loop":
                adv = 0.8 * r_loop
                th = np.linspace(0, 2 * np.pi, 70)
                lx_t = lx + adv * th / (2 * np.pi)
                pts.append(np.stack([lx_t + r_loop * np.sin(th), base(lx_t) + side * r_loop * (1 - np.cos(th))], 1))
                x = lx + adv
            elif kind == "heart":
                hp = heart_from_tip(r_heart)  # always upright
                pts.append(hp + [lx, base(lx)])
                x = lx + step
            else:
                x = lx
        path = np.vstack(pts).astype(np.float32)
        return path

    def _render(self, v: int) -> tuple[np.ndarray, np.ndarray, int]:
        """Draw version v of the ribbon once, and keep only the rows it covers."""
        cv = Canvas(self.h, self.w)
        p = self.paths[v]
        cv.stroke(p, PINK, self.width, False, CRAYON, self.rng(200, v))
        rows = np.flatnonzero(cv.a.max(1))
        pad = int(self.wave) + 3
        y0, y1 = max(0, rows.min() - pad), min(self.h, rows.max() + pad + 1)
        a = cv.a[y0:y1].astype(np.float32) / 255
        return cv.col[y0:y1].astype(np.float32) * a[:, :, None], a, y0

    def _dy(self, x, t: float):
        """How far the ribbon is bent down at x, time t: a slow wave running along it."""
        return self.wave * np.sin(2 * np.pi * (x / (0.7 * self.w) - 0.22 * t))

    def _ribbon(self, cv: Canvas, i: int) -> None:
        v, t = self.version(i), i / self.fps
        progress = self.reveal(i, 0)
        if progress < 1:  # draw-on: the ribbon is drawn live, from left to right
            p = self.paths[v].copy()
            p[:, 1] += self._dy(p[:, 0], t)
            cv.stroke(p, PINK, self.width, False, CRAYON, self.rng(200, v), progress)
            return
        if v not in self.cache:
            self.cache[v] = self._render(v)
        pm, a, y0 = self.cache[v]
        hh = a.shape[0]
        gx = np.arange(self.w, dtype=np.float32)
        map_x = np.broadcast_to(gx, (hh, self.w))
        map_y = np.arange(hh, dtype=np.float32)[:, None] - self._dy(gx, t).astype(np.float32)[None]
        a2 = cv2.remap(a, map_x, map_y, cv2.INTER_LINEAR, borderValue=0)
        pm2 = cv2.remap(pm, map_x, map_y, cv2.INTER_LINEAR, borderValue=(0, 0, 0))
        col = pm2 / np.maximum(a2, 1e-4)[:, :, None]
        cv.paint((np.clip(a2, 0, 1) * 255 + 0.5).astype(np.uint8), 0, y0, np.clip(col, 0, 255))

    # The small doodles ---------------------------------------------------------------------------
    def _setup(self, dist: np.ndarray) -> None:
        rng, u, short = self.rng(2), self.u, min(self.w, self.h)
        self.paths = []
        base = self._path(dist)
        for v in range(VERSIONS):
            r = self.rng(100, v)
            self.paths.append(base + smooth_noise(r, len(base), 1.6 * u, closed=False))

        # Stars, sparkles and hearts in the empty space near the head (not on the face or the ribbon).
        sc = self.w / dist.shape[1]
        yy, xx = np.mgrid[0:dist.shape[0], 0:dist.shape[1]] * sc
        c, hr = self.head.center, self.head.radius
        near = np.hypot(xx - c[0], (yy - c[1]) * 1.2) < max(4.2 * hr, 0.3 * short)
        kinds = ["star"] * self.count(4) + ["sparkle"] * self.count(4) + ["heart"] * self.count(3)
        radii = [short * rng.uniform(0.026, 0.045) for _ in kinds]
        ribbon = [(p, self.width + self.wave + 6 * u) for p in base[::6]]
        spots = scatter(dist * near, (self.w, self.h), [1.2 * r for r in radii], rng, gap=14 * u,
                        avoid=[(c, 1.25 * hr)], taken=ribbon)
        self.items = []
        for n, (kind, r, pos) in enumerate(zip(kinds, radii, spots, strict=True)):
            color = (PURPLE, YELLOW)[n % 2]
            line = float(np.clip(0.12 * r, 2.6 * u, 4.5 * u))
            if kind == "star":
                def make(rng, r=r, color=color, line=line):
                    pts = star(r, 5, 0.45, rng.uniform(-0.3, 0.3)) + smooth_noise(rng, 10, 0.03 * r)
                    return [Mark(pts, color, line, True, CRAYON, seed=int(rng.integers(2**31)))]
            elif kind == "sparkle":
                def make(rng, r=r, color=color, line=line):
                    pts = sparkle(r, 0.32) + smooth_noise(rng, 64, 0.012 * r)
                    return [Mark(pts, color, line, True, CRAYON, seed=int(rng.integers(2**31)))]
            else:
                def make(rng, r=r):
                    return [Mark(heart(0.75 * r) + smooth_noise(rng, 48, 0.02 * r), SOFT_PINK)]
            self.items.append({"doodle": self.doodles(make, 10 + n), "pos": pos, "rot": rng.uniform(-0.35, 0.35),
                               "phase": rng.uniform(0, 6.3), "start": 6 + 0.6 * n})

    def draw(self, i: int, mask_half: np.ndarray, view=None, people=None, **_) -> Canvas:  # noqa: ARG002
        cv = Canvas(self.h, self.w)
        if not self.head.update(people, mask_half, (self.w, self.h)):
            return cv
        if self.items is None:
            self._setup(distance_outside(mask_half))
        self._ribbon(cv, i)
        self.draw_items(cv, self.items, i)
        cv.a = self.grain.apply(cv.a, self.version(i))
        return cv
