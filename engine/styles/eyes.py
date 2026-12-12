"""Eyes style: hand-drawn line-art around each eye, IN FRONT of the person: the eye becomes the middle of a
leaf, a fish or a flower, in blue and orange crayon, with little bubble circles rising beside it.

Needs MediaPipe face landmarks (pip install mediapipe). Without them this style is not offered.
The art is anchored to the eye corners (smoothed), so it follows the head and ignores blinks.
The seed picks the motif.

Reference images: (none given yet; add the file names here)
"""
from __future__ import annotations

import numpy as np

from ..helpers import CRAYON, Canvas, Grain
from .base import VERSIONS, Smooth, Style
from .shapes import circle, smooth_noise

BLUE = (205, 115, 35)  # BGR
ORANGE = (30, 140, 255)
MOTIFS = ("leaf", "fish", "flower")
BUBBLES = 4
SIZE = 1.35  # motif size against the eye


def _lens(x0: float, x1: float, h_top: float, h_bot: float, n: int = 48, sharp: float = 0.85) -> np.ndarray:
    """A closed almond from x0 to x1 (pointed ends), h_top above and h_bot below the middle line."""
    s = np.linspace(0, 1, n // 2 + 1)
    x = x0 + (x1 - x0) * s
    bulge = np.sin(np.pi * s) ** sharp
    top = np.stack([x, -h_top * bulge], 1)
    bot = np.stack([x[::-1], h_bot * bulge[::-1]], 1)
    return np.vstack([top, bot[1:-1]]).astype(np.float32)


def motif_lines(kind: str, rng) -> list[tuple[np.ndarray, tuple, bool, float]]:
    """One hand-drawn version of a motif, in eye units: the eye runs from x=-0.5 (inner corner) to
    x=0.5 (outer corner), y points down. Returns (points, colour, closed, width factor)."""
    def wob(p, amount=0.018, closed=True):
        return (p + smooth_noise(rng, len(p), amount, closed)).astype(np.float32)

    out = []
    if kind == "leaf":
        out.append((wob(_lens(-0.58, 1.0, 0.46, 0.42, sharp=0.8)), BLUE, True, 1.0))
        stem = np.stack([np.linspace(0.95, 1.38, 12), 0.08 * np.linspace(0, 1, 12) ** 2], 1)
        out.append((wob(stem, 0.01, False), ORANGE, False, 0.9))
        for x, side in ((0.62, -1), (0.62, 1), (0.8, -1), (0.8, 1)):  # veins, outside the eye only
            v = np.stack([np.linspace(x, x - 0.12, 6), side * np.linspace(0.05, 0.27 - 0.25 * (x - 0.6), 6)], 1)
            out.append((wob(v, 0.006, False), ORANGE, False, 0.7))
    elif kind == "fish":
        out.append((wob(_lens(-0.6, 0.86, 0.48, 0.44, sharp=0.6)), BLUE, True, 1.0))
        tail = np.float32([[0.84, 0.0], [1.28, -0.36], [1.18, 0.0], [1.28, 0.36]])
        out.append((wob(np.vstack([np.linspace(tail[k], tail[(k + 1) % 4], 6, endpoint=False) for k in range(4)]),
                        0.012), ORANGE, True, 0.9))
        fin = np.stack([np.linspace(-0.05, 0.3, 10), -0.5 - 0.2 * np.sin(np.linspace(0, np.pi, 10))], 1)
        out.append((wob(fin, 0.008, False), ORANGE, False, 0.8))
        for k in range(2):  # scales behind the eye
            a = np.linspace(-1.1, 1.1, 10)
            arc = np.stack([0.63 + 0.12 * k + 0.08 * np.cos(a), 0.22 * np.sin(a)], 1)
            out.append((wob(arc, 0.006, False), BLUE, False, 0.6))
    else:  # flower: petals all around the eye, an orange ring hugging it
        out.append((wob(_lens(-0.55, 0.62, 0.34, 0.3, sharp=0.55)), ORANGE, True, 0.85))
        n = 8
        for k in range(n):
            a = 2 * np.pi * (k + 0.5 * rng.uniform(-0.2, 0.2)) / n
            if np.cos(a) < -0.6:  # no petals towards the nose: they would run into the other eye's
                continue
            base = np.float32([0.035 + 0.585 * np.cos(a), 0.34 * np.sin(a)])
            out_dir = np.float32([np.cos(a), np.sin(a) * 0.8])
            out_dir /= np.linalg.norm(out_dir)
            side = np.float32([-out_dir[1], out_dir[0]])
            t = np.linspace(0, 2 * np.pi, 24, endpoint=False)
            length = 0.3 * rng.uniform(0.85, 1.15)
            petal = base + np.outer(length * (1 - np.cos(t)) / 2, out_dir) + np.outer(0.11 * np.sin(t), side)
            out.append((wob(petal.astype(np.float32), 0.01), BLUE, True, 0.85))
    return out


class EyesStyle(Style):
    SEED = 83
    NEEDS_PEOPLE = True
    NEEDS_LANDMARKS = True

    def __init__(self, w: int, h: int, fps: float = 24, seed: int | None = None, **opts):
        super().__init__(w, h, fps, seed, **opts)
        self.grain = Grain(h, w, seed=self.seed, strength=0.3)
        rng = self.rng(0)
        self.kind = MOTIFS[int(rng.integers(len(MOTIFS)))]
        # Versions per eye (0 and 1), so the two eyes are not exact mirror copies.
        self.lines = [[motif_lines(self.kind, self.rng(10 + side, v)) for v in range(VERSIONS)] for side in (0, 1)]
        self.bubbles = [{"x": rng.uniform(0.7, 1.35), "r": rng.uniform(0.05, 0.11), "speed": rng.uniform(0.25, 0.45),
                         "phase": rng.uniform(0, 1), "color": (ORANGE, BLUE)[k % 2]} for k in range(BUBBLES)]
        self.smooth: dict[tuple[int, int], Smooth] = {}

    def _eye_frame(self, key: tuple[int, int], outline: np.ndarray):
        """Smoothed (centre, x axis, y axis, eye length) from an eye outline (16 points, corners at 0 and 8)."""
        corners = self.smooth.setdefault(key, Smooth(0.6))(np.stack([outline[0], outline[8]]))
        outer, inner = corners
        x = outer - inner
        length = float(np.linalg.norm(x))
        if length < 4:
            return None
        x = x / length
        y = np.array([-x[1], x[0]])
        if y[1] < 0:  # y points down the face
            y = -y
        return (outer + inner) / 2, x, y, length

    def draw(self, i: int, mask_half: np.ndarray, view=None, people=None, **_) -> Canvas:  # noqa: ARG002
        cv = Canvas(self.h, self.w)
        front = cv.front = Canvas(self.h, self.w)
        v, t = self.version(i), i / self.fps
        progress = self.reveal(i, 0)
        for p, person in enumerate(people or []):
            if person.eyes is None:
                continue
            for side, outline in enumerate(person.eyes):
                got = self._eye_frame((p, side), np.asarray(outline, np.float64))
                if got is None:
                    continue
                c, x, y, length = got
                scale = SIZE * length * (1 + 0.03 * np.sin(2 * np.pi * 0.6 * t + side))
                m = np.stack([x, y], 1) * scale  # eye units -> frame pixels
                width = max(2.6 * self.u, 0.085 * length)
                rng = self.rng(400 + side, v)
                for pts, color, closed, wf in self.lines[side][v]:
                    cv_pts = (pts @ m.T + c).astype(np.float32)
                    front.stroke(cv_pts, color, width * wf, closed, CRAYON, rng, progress)
                for k, b in enumerate(self.bubbles):  # bubbles drift up from above the outer corner, then pop
                    life = (b["phase"] + b["speed"] * t) % 1.0
                    at = np.float32([b["x"] + 0.1 * np.sin(6 * life + k), -0.45 - 1.1 * life])
                    r = b["r"] * (0.7 + 0.6 * life)
                    ring = circle(r, 20) + smooth_noise(self.rng(500 + k, v), 20, 0.08 * r) + at
                    front.stroke((ring @ m.T + c).astype(np.float32), b["color"], 0.7 * width, True, CRAYON, rng, progress)
        front.a = self.grain.apply(front.a, v)
        return cv
