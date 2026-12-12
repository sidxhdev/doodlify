"""Shapes the styles share (all around (0, 0), size r), and picking empty spots around the person."""
from __future__ import annotations

import numpy as np

from ..helpers import star_points


def smooth_noise(rng, n: int, amount: float, closed: bool = True) -> np.ndarray:
    """Gentle hand wobble for n points: random offsets, smoothed so lines stay clean."""
    noise = rng.normal(0, amount, (n, 2))
    if n < 5:
        return noise
    k = np.ones(5) / 5
    pad = np.concatenate([noise[-4:], noise, noise[:4]]) if closed else np.pad(noise, ((4, 4), (0, 0)), "edge")
    return 1.8 * np.stack([np.convolve(pad[:, i], k, mode="same") for i in range(2)], 1)[4:4 + n]


def star(r: float, n: int = 5, inner: float = 0.45, rot: float = 0.0) -> np.ndarray:
    return star_points((0, 0), r, r * inner, n, rot)


def sparkle(r: float, thin: float = 0.32, tall: float = 1.0) -> np.ndarray:
    """A 4-point sparkle: sharp tips and sides curving inward (a stretched astroid).

    `thin` is how far the sides pinch in, as a fraction of r; `tall` stretches it up and down."""
    p = float(np.log(max(thin, 0.02) / np.sqrt(2)) / np.log(np.sqrt(0.5)))
    # Points spread evenly along the outline: uniform angles would bunch them at the tips.
    t = np.linspace(0, 2 * np.pi, 400, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    pts = np.stack([np.sign(s) * np.abs(s) ** p, -tall * np.sign(c) * np.abs(c) ** p], 1) * r
    seg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    at = np.linspace(0, seg[-1], 64, endpoint=False)
    return np.stack([np.interp(at, seg, pts[:, 0]), np.interp(at, seg, pts[:, 1])], 1).astype(np.float32)


def heart(r: float, n: int = 48) -> np.ndarray:
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    x = 16 * np.sin(t) ** 3
    y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    return (np.stack([x, y + 2], 1) * r / 17).astype(np.float32)


def circle(r: float, n: int = 32) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([r * np.cos(a), r * np.sin(a)], 1).astype(np.float32)


def ring(r: float, rng, wobble: float = 0.04, n: int = 120) -> np.ndarray:
    """A hand-drawn circle: slightly out of round and wavy."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    k1, k2, k3 = rng.uniform(0, 2 * np.pi, 3)
    rr = r * (1 + wobble * (0.6 * np.sin(2 * a + k1) + 0.3 * np.sin(3 * a + k2) + 0.2 * np.sin(5 * a + k3)))
    sx = 1 + rng.normal(0, 0.03)
    return np.stack([sx * rr * np.cos(a), rr * np.sin(a) / sx], 1).astype(np.float32)


def spiral(r: float, turns: float, rng, clockwise: bool = True, steps: int = 110) -> np.ndarray:
    th = np.linspace(0, turns * 2 * np.pi, steps)
    rr = r * (0.08 + 0.92 * th / th[-1]) * (1 + 0.04 * np.sin(3 * th + rng.uniform(0, 6)))
    th = th + rng.uniform(0, 2 * np.pi)
    sign = 1 if clockwise else -1
    return np.stack([rr * np.cos(sign * th), rr * np.sin(sign * th)], 1).astype(np.float32)


def squiggle(length: float, amp: float, waves: float, phase: float = 0.0, steps: int = 40) -> np.ndarray:
    x = np.linspace(-length / 2, length / 2, steps)
    y = amp * np.sin(np.linspace(0, waves * 2 * np.pi, steps) + phase)
    return np.stack([x, y], 1).astype(np.float32)


def rotate(pts, a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    return (np.asarray(pts, np.float32) @ np.float32([[c, -s], [s, c]]).T).astype(np.float32)


def plus(r: float) -> list[np.ndarray]:
    return [np.float32([[-r, 0], [r, 0]]), np.float32([[0, -r], [0, r]])]


def cross(r: float) -> list[np.ndarray]:
    return [rotate(p, np.pi / 4) for p in plus(r)]


def asterisk(r: float) -> list[np.ndarray]:
    return [rotate(np.float32([[0, -r], [0, r]]), a) for a in (0, np.pi / 3, 2 * np.pi / 3)]


def exclamation(r: float) -> tuple[list[np.ndarray], np.ndarray]:
    """(lines, dot centre)."""
    return [np.float32([[0, -r], [0.05 * r, 0.35 * r]])], np.float32([0.02 * r, 0.8 * r])


def smile(r: float) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """(lines: the smile, eye centres)."""
    a = np.linspace(0.15 * np.pi, 0.85 * np.pi, 16)
    mouth = np.stack([0.75 * r * np.cos(a), 0.1 * r + 0.55 * r * np.sin(a)], 1).astype(np.float32)
    return [mouth], [np.float32([-0.35 * r, -0.3 * r]), np.float32([0.35 * r, -0.3 * r])]


def scatter(dist_half: np.ndarray, frame_wh: tuple[int, int], radii: list[float], rng, gap: float = 0.0,
            avoid: list[tuple[np.ndarray, float]] | None = None, edge: float = 0.0,
            taken: list[tuple[np.ndarray, float]] | None = None) -> list[np.ndarray | None]:
    """Spots for shapes of the given radii (frame px) in the empty space around the person.

    Shapes keep clear of the person (by `gap`), of each other and of `avoid` circles (for example
    the face). `edge` > 0 lets shapes hang over the frame edge by that fraction of their size.
    Bigger shapes are placed first. A shape that does not fit gets None.
    """
    w, h = frame_wh
    sc = w / dist_half.shape[1]
    step = max(4.0, min(w, h) / 40)
    gx, gy = np.meshgrid(np.arange(step / 2, w, step), np.arange(step / 2, h, step))
    cand = np.stack([gx.ravel(), gy.ravel()], 1)
    cand = cand + rng.uniform(-step / 2, step / 2, cand.shape)
    cand = np.clip(cand, 0, [w - 1, h - 1])
    clear = dist_half[(cand[:, 1] / sc).astype(int).clip(0, dist_half.shape[0] - 1),
                      (cand[:, 0] / sc).astype(int).clip(0, dist_half.shape[1] - 1)] * sc
    placed: list[tuple[np.ndarray, float]] = list(taken or []) + list(avoid or [])
    out: list[np.ndarray | None] = [None] * len(radii)
    for k in np.argsort(radii)[::-1]:
        r = radii[k]
        inside = r * (1 - edge)
        ok = (clear >= r + gap) & (cand[:, 0] >= inside) & (cand[:, 0] <= w - inside) & \
             (cand[:, 1] >= inside) & (cand[:, 1] <= h - inside)
        if placed:
            centres = np.array([p for p, _ in placed])
            sizes = np.array([s for _, s in placed])
            d = np.linalg.norm(cand[:, None, :] - centres[None], axis=2) - sizes[None] - r
            room = d.min(1)
            ok &= room > 0
        else:
            room = np.full(len(cand), 1e9)
        if not ok.any():
            continue
        # Prefer spots with room around them, with some chance so layouts differ by seed.
        score = np.minimum(room, 3 * r) * rng.uniform(0.5, 1.0, len(cand))
        score[~ok] = -1
        best = int(np.argmax(score))
        out[k] = cand[best].astype(np.float32)
        placed.append((cand[best], r))
    return out


def runs(pts: np.ndarray, ok: np.ndarray, closed: bool, min_len: int = 4) -> list[np.ndarray]:
    """The stretches of a line where `ok` is true, as separate open lines."""
    if ok.all():
        return [pts] if not closed else [np.vstack([pts, pts[:1]])]
    if not ok.any():
        return []
    if closed:  # start at a gap, so a stretch does not wrap around the end
        start = int(np.argmin(ok))
        pts, ok = np.roll(pts, -start, 0), np.roll(ok, -start)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], ok.astype(np.int8), [0]])))
    return [pts[a:b] for a, b in zip(edges[::2], edges[1::2], strict=True) if b - a >= min_len]
