"""Crayon style: three coloured outlines around the person, plus stars, sparkles and dots.

The stars, sparkles and dots sit next to the head, the shoulders and (with face and pose landmarks)
the hands: each walks out from its spot until it is clear of the person, so none cover the face.
Spots that are not found fall back to walking out from the middle of the person.
"""
from __future__ import annotations

import numpy as np

from ..helpers import CRAYON, Canvas, Grain, distance_outside, outline_strokes, star_points
from .base import VERSIONS, Doodle, HeadTracker, Mark, Style, Tracker, circle_points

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
# Where each doodle sits: (spot, direction it walks out in, radians; 0 = right, -pi/2 = up).
SPOTS = [("head", -np.pi / 2), ("head", -np.pi / 2 - 0.75), ("head", -np.pi / 2 + 0.75), ("head", -np.pi + 0.15),
         ("head", -0.15), ("left", -np.pi + 0.35), ("left", -np.pi / 2 - 0.55), ("right", -0.35),
         ("right", -np.pi / 2 + 0.55), ("hand0", None), ("hand1", None), ("head", -np.pi / 2 - 1.2)]


class CrayonStyle(Style):
    SEED = 7
    NEEDS_PEOPLE = True

    def __init__(self, w: int, h: int, fps: float = 24, seed: int | None = None, **opts):
        super().__init__(w, h, fps, seed, **opts)
        self.grain = Grain(h, w, seed=self.seed)
        rng = np.random.default_rng(self.seed)
        kinds = ["star"] * 5 + ["sparkle"] * 4 + ["dot"] * 3
        rng.shuffle(kinds)
        self.items = [{
            "kind": kind,
            "angle": -np.pi / 2 + (i + rng.uniform(-0.3, 0.3)) * 2 * np.pi / len(kinds),
            "reach": rng.uniform(0.0, 1.0),
            "size": rng.uniform(*ITEM_SIZES[kind]),
            "phase": rng.uniform(0, 2 * np.pi),
            "shake": rng.normal(0, 1.2 * self.u, (VERSIONS, 2)),  # each version sits a little differently
            "pos": None,     # smoothed position on screen
            "doodle": None,  # made on the first frame, once the person's size is known
            "spot": SPOTS[i % len(SPOTS)][0],
            "dir": SPOTS[i % len(SPOTS)][1] if SPOTS[i % len(SPOTS)][1] is not None else rng.uniform(-np.pi, 0),
        } for i, kind in enumerate(kinds)]
        self.tracker = Tracker(w)
        self.head = HeadTracker(keep=0.75)

    def _start(self, it: dict, people) -> np.ndarray | None:
        """Where the doodle starts walking out from: its spot on the person, or None when not found."""
        if not self.head.ready:
            return None
        person = people[0] if people else self.head.person
        spot = it["spot"]
        if spot in ("left", "right") and person is not None and person.shoulders is not None:
            sh = np.asarray(person.shoulders[0 if spot == "left" else 1], np.float32)
            if np.linalg.norm(sh - self.head.center) < 5 * self.head.radius:
                return sh
        if spot.startswith("hand") and person is not None and len(person.hands) > int(spot[-1]):
            return np.asarray(person.hands[int(spot[-1])], np.float32)
        return self.head.center  # the head, and the fallback for spots that were not found

    def _marks(self, kind: str, r: float, rng) -> list[Mark]:
        u = self.u
        seed = lambda: int(rng.integers(2**31))  # noqa: E731
        if kind == "star":
            pts = star_points((0, 0), r, r * 0.48, 5) + rng.normal(0, 0.6 * u, (10, 2))
            outer = star_points((0, 0), r * 1.2, r * 0.6, 5, 0.03) + rng.normal(0, 0.8 * u, (10, 2))
            return [Mark(pts, STAR_FILL, hatch=STAR_HATCH, hatch_space=6 * u, hatch_width=2 * u),
                    Mark(pts, RED, 3.5 * u, True, CRAYON, seed=seed()),
                    Mark(outer, RED, 2.5 * u, True, CRAYON, seed=seed())]
        if kind == "sparkle":
            return [Mark(star_points((0, 0), r, r * 0.22, 4) + rng.normal(0, 0.5 * u, (8, 2)), RED)]
        return [Mark(circle_points(r), DOT)]

    def draw(self, i: int, mask_half: np.ndarray, view=None, people=None, **_) -> Canvas:  # noqa: ARG002
        cv = Canvas(self.h, self.w)
        if not self.tracker.update(mask_half):
            return cv
        self.head.update(people, mask_half, (self.w, self.h))
        u, v, t = self.u, self.version(i), i / self.fps
        box = self.tracker.box
        dist = distance_outside(mask_half)
        k = mask_half.shape[1] / 640

        base_r = float(np.clip(0.08 * max(box[2], box[3]), 20 * u, 56 * u))
        for n, it in enumerate(self.items):
            radius = base_r * it["size"] * 1.25
            gap = (48 + 38 * it["reach"]) * k
            start = self._start(it, people)
            found = None
            if start is not None:
                found = self.tracker.walk_out(start, it["dir"], dist, gap, radius)
            if found is None:  # no spot, or it would leave the frame: the old way, out from the middle
                found = self.tracker.walk_out(box[:2], it["angle"], dist, gap, radius)
            if found is None:
                it["pos"] = None
                continue
            it["pos"] = found if it["pos"] is None else 0.6 * it["pos"] + 0.4 * found
            if it["doodle"] is None:
                it["ref"] = base_r * it["size"]
                it["doodle"] = Doodle([self._marks(it["kind"], it["ref"], self.rng(n, ver))
                                       for ver in range(VERSIONS)])
            r = base_r * it["size"] * (1 + 0.12 * np.sin(2 * np.pi * 1.2 * t + it["phase"]))
            rot = 0.2 * np.sin(2 * np.pi * 0.6 * t + it["phase"])
            it["doodle"].draw(cv, v, it["pos"] + it["shake"][v], r / it["ref"], rot, self.reveal(i, 2 + 0.75 * n))

        drawn = self.reveal(i, 0)
        for o, (d, color) in enumerate(OUTLINES):
            rng = self.rng(100 + o, v)
            r = d * k
            for pts, closed in outline_strokes(dist, r, max(1.0, r * 0.5), 0.5, 0.08, (self.w, self.h),
                                               smooth=9, step=7 * u, amp=1.6 * u, waves=rng.integers(5, 9),
                                               phase=rng.uniform(0, 2 * np.pi), rng=rng, jitter=0.8 * u):
                cv.stroke(pts, color, 11 * u, closed, CRAYON, rng, drawn)

        cv.a = self.grain.apply(cv.a, v)
        return cv
