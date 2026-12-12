"""What all styles share: the boil (3 hand-drawn versions, cycled), draw-on, doodles made of marks,
and following the person.

A doodle is a list of marks (strokes and filled shapes) around its own centre. Each doodle is
drawn in VERSIONS slightly different ways (seeded), once, and kept as a small picture (a sprite).
Every frame then shows one version, moved, scaled and turned into place. Cycling the versions at
`boil_fps` gives the "boiling" look of hand-drawn animation without new random shapes every frame.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from ..helpers import PLAIN, Brush, Canvas, unit

VERSIONS = 3
BOIL_FPS = 12.0    # how often the hand-drawn version changes: 12 = every 2 frames at 24 fps
DRAW_FRAMES = 8    # draw-on: how many frames a doodle takes to appear
INTENSITY = {"low": 0.6, "medium": 1.0, "high": 1.5}  # how many shapes a style draws


@dataclass
class Mark:
    """One stroke or filled shape of a doodle, in pixels around the doodle's centre (0, 0)."""

    pts: np.ndarray
    color: tuple
    width: float = 0.0              # line width; 0 means a filled shape
    closed: bool = False
    brush: Brush = PLAIN
    hatch: tuple | None = None      # filled shapes: colour of diagonal hatching lines
    hatch_space: float = 6.0
    hatch_width: float = 2.0
    seed: int = 0                   # the hand-drawn variation of this stroke
    image: np.ndarray | None = None  # a picture doodle (coverage 0-1) stretched over pts (4 corners)

    def length(self) -> float:
        p = np.asarray(self.pts, np.float32)
        if self.closed or self.width <= 0:
            p = np.vstack([p, p[:1]])
        ln = float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())
        return ln if self.width > 0 else 0.4 * ln  # a fill appears in one go: count it as short


def draw_marks(cv: Canvas, marks: list[Mark], center, scale: float = 1.0, rot: float = 0.0,
               progress: float = 1.0) -> None:
    """Draw marks around `center`. progress < 1 draws them one after another, for draw-on."""
    c, s = np.cos(rot), np.sin(rot)
    m = np.float32([[c, -s], [s, c]]) * scale
    center = np.asarray(center, np.float32)
    lengths = [mk.length() for mk in marks]
    done = progress * sum(lengths)
    for mk, ln in zip(marks, lengths, strict=True):
        local = 1.0 if progress >= 1 else float(np.clip(done / max(ln, 1e-6), 0, 1))
        done -= ln
        if local <= 0:
            break
        pts = np.asarray(mk.pts, np.float32) @ m.T + center
        rng = np.random.default_rng(mk.seed)
        if mk.width > 0:
            cv.stroke(pts, mk.color, mk.width * scale, mk.closed, mk.brush, rng, local)
            continue
        if local < 1:  # fills pop in from their middle
            mid = pts.mean(0)
            pts = mid + (pts - mid) * (1 - (1 - local) ** 2)
        if mk.image is not None:
            _draw_image(cv, mk.image, pts, mk.color)
        elif mk.hatch is not None:
            cv.fill_hatched(pts, mk.color, mk.hatch, mk.hatch_space * scale, mk.hatch_width * scale)
        else:
            cv.fill(pts, mk.color)


def _draw_image(cv: Canvas, image: np.ndarray, corners: np.ndarray, color) -> None:
    """Stretch a coverage image over 4 corners (top-left, top-right, bottom-right, bottom-left) in one colour."""
    x0, y0 = np.floor(corners.min(0)).astype(int) - 1
    x1, y1 = np.ceil(corners.max(0)).astype(int) + 2
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, cv.w), min(y1, cv.h)
    if x1 <= x0 or y1 <= y0:
        return
    h, w = image.shape
    src = np.float32([[0, 0], [w, 0], [0, h]])
    dst = np.float32([corners[0], corners[1], corners[3]]) - [x0, y0]
    m = cv2.getAffineTransform(src, dst.astype(np.float32))
    a = cv2.warpAffine(image, m, (x1 - x0, y1 - y0), flags=cv2.INTER_AREA if abs(m[0, 0]) < 1 else cv2.INTER_LINEAR)
    cv.paint((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), x0, y0, color)


WHITE = (255, 255, 255)
STICKER_SHADOW = (60, 55, 50)


class Sprite:
    """Marks drawn once into a small picture, then placed (moved, scaled, turned) every frame.

    `sticker` > 0 adds a white border that many pixels wide, plus a soft shadow, like a die-cut sticker.
    """

    def __init__(self, marks: list[Mark], sticker: float = 0.0):
        ext = 4.0
        for mk in marks:
            p = np.asarray(mk.pts, np.float32)
            ext = max(ext, float(np.abs(p).max()) + 1.6 * mk.width + 4)
        ext += 2.2 * sticker
        n = int(np.ceil(2 * ext)) | 1
        self.c = (n - 1) / 2
        cv = Canvas(n, n)
        draw_marks(cv, marks, (self.c, self.c))
        if sticker > 0:
            art = cv
            cv = Canvas(n, n)
            b = max(1, int(round(sticker)))
            disk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * b + 1, 2 * b + 1))
            solid = cv2.morphologyEx((art.a > 40).astype(np.uint8) * 255, cv2.MORPH_CLOSE, disk)
            border = cv2.GaussianBlur(cv2.dilate(solid, disk), (0, 0), 0.8)
            shift = np.float32([[1, 0, 0.35 * b], [0, 1, 0.55 * b]])
            shadow = cv2.GaussianBlur(cv2.warpAffine(border, shift, (n, n)), (0, 0), 0.6 * b) * 0.4
            cv.paint(shadow.astype(np.uint8), 0, 0, STICKER_SHADOW)
            cv.paint(border, 0, 0, WHITE)
            cv.paint(art.a, 0, 0, art.col)
        a = cv.a.astype(np.float32) / 255
        self.a = a
        self.pm = cv.col.astype(np.float32) * a[:, :, None]  # premultiplied: no dark fringes when resampled
        self.ext = ext

    def place(self, cv: Canvas, center, scale: float = 1.0, rot: float = 0.0) -> None:
        paste(cv, self.pm, self.a, (self.c, self.c), center, scale, rot)


def paste(cv: Canvas, pm: np.ndarray, a: np.ndarray, anchor, center, scale: float = 1.0, rot: float = 0.0) -> None:
    """Paint a premultiplied picture (pm colour, a alpha 0-1) onto cv: its `anchor` pixel goes to `center`,
    scaled and turned. Premultiplied colour keeps edges clean (no dark fringes) when it is resampled."""
    h, w = a.shape
    c, s = np.cos(rot) * scale, np.sin(rot) * scale
    rs = np.float32([[c, -s], [s, c]])
    corners = (np.float32([[0, 0], [w, 0], [w, h], [0, h]]) - anchor) @ rs.T + np.asarray(center, np.float32)
    x0, y0 = np.floor(corners.min(0)).astype(int) - 1
    x1, y1 = np.ceil(corners.max(0)).astype(int) + 2
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, cv.w), min(y1, cv.h)
    if x1 <= x0 or y1 <= y0:
        return
    t = np.asarray(center, np.float32) - [x0, y0] - rs @ np.asarray(anchor, np.float32)
    m = np.hstack([rs, t[:, None]]).astype(np.float32)
    size = (x1 - x0, y1 - y0)
    a2 = cv2.warpAffine(a, m, size, flags=cv2.INTER_LINEAR, borderValue=0)
    pm2 = cv2.warpAffine(pm, m, size, flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))
    col = pm2 / np.maximum(a2, 1e-4)[:, :, None]
    cv.paint((np.clip(a2, 0, 1) * 255 + 0.5).astype(np.uint8), x0, y0, np.clip(col, 0, 255))


class Film:
    """A black and white film look: grain, a vignette and a dark slide frame with rounded corners."""

    GRAINS = 4

    def __init__(self, w: int, h: int, seed: int):
        rng = np.random.default_rng([seed, 77])
        short = min(w, h)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
        self.vignette = (1 - 0.38 * np.clip(r - 0.35, 0, None) ** 1.6).astype(np.float32)
        self.grain = []
        for _ in range(self.GRAINS):
            g = rng.normal(0, 1, (h // 2 + 1, w // 2 + 1)).astype(np.float32)
            g = cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR)[:h, :w]
            self.grain.append(g * 11)
        # The slide frame: dark outside a rounded rectangle, with a soft inner edge.
        m, rad = 0.035 * short, 0.06 * short
        dx = np.clip(np.maximum(m + rad - xx, xx - (w - m - rad)), 0, None)
        dy = np.clip(np.maximum(m + rad - yy, yy - (h - m - rad)), 0, None)
        outside = np.hypot(dx, dy) - rad
        self.frame = np.clip(outside / 1.5 + 0.5, 0, 1).astype(np.float32)
        self.n = 0

    def photo(self, img: np.ndarray) -> np.ndarray:
        """Black and white with grain and a vignette: done to the photo before the doodles, so they stay in colour."""
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
        g = (g - 128) * 1.12 + 128  # a little more contrast, like film
        g = g * self.vignette + self.grain[self.n % self.GRAINS]
        self.n += 1
        return cv2.cvtColor(np.clip(g, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)

    def mount(self, img: np.ndarray) -> np.ndarray:
        """The dark slide frame, over everything."""
        f = self.frame[:, :, None]
        return (img.astype(np.float32) * (1 - f) + 22 * f).astype(np.uint8)


@dataclass
class Doodle:
    """A doodle in VERSIONS hand-drawn versions. Sprites are made the first time they are needed."""

    versions: list[list[Mark]]
    sticker: float = 0.0  # white sticker border width in pixels (0 = none)
    sprites: list = field(default_factory=list)

    def sprite(self, v: int) -> Sprite:
        if not self.sprites:
            self.sprites = [None] * len(self.versions)
        if self.sprites[v] is None:
            self.sprites[v] = Sprite(self.versions[v], self.sticker)
        return self.sprites[v]

    def draw(self, cv: Canvas, version: int, center, scale: float = 1.0, rot: float = 0.0,
             progress: float = 1.0) -> None:
        v = version % len(self.versions)
        if progress < 1:  # drawing on: draw the strokes live, part by part
            draw_marks(cv, self.versions[v], center, scale, rot, progress)
        else:
            self.sprite(v).place(cv, center, scale, rot)


class Style:
    """Base for styles: seed, boil, draw-on and intensity. Subclasses implement draw().

    draw() returns a Canvas that goes BEHIND the person. Anything a style puts on `canvas.front`
    goes IN FRONT of the person. prepare() can change the picture before the doodles go on and finish()
    the whole finished frame (the film look uses both).
    """

    SEED = 7
    NEEDS_PEOPLE = False     # True: draw() gets `people` (heads, eyes, shoulders)
    NEEDS_LANDMARKS = False  # True: the style only works with MediaPipe face landmarks
    NEEDS_FRAME = False      # True: draw() gets the frame picture and the full-size person alpha

    def __init__(self, w: int, h: int, fps: float = 24, seed: int | None = None, boil_fps: float = BOIL_FPS,
                 draw_on: bool = False, intensity: str = "medium", **options):
        self.w, self.h, self.fps = w, h, fps
        self.u = unit(w, h)
        self.seed = self.SEED if seed is None else int(seed) & 0x7FFFFFFF
        self.boil_fps = boil_fps
        self.draw_on = draw_on
        self.amount = INTENSITY.get(intensity, 1.0)
        self.options = options  # extra settings, for example film
        self.film = Film(w, h, self.seed) if options.get("film") else None

    def count(self, n: float) -> int:
        """How many of something to draw, after intensity."""
        return max(1, int(round(n * self.amount)))

    def prepare(self, frame: np.ndarray) -> np.ndarray:
        """Change the picture before the doodles go on (the film look's black and white)."""
        return self.film.photo(frame) if self.film is not None else frame

    def finish(self, frame: np.ndarray) -> np.ndarray:
        """Change the whole finished frame, doodles included (the film look's slide frame)."""
        return self.film.mount(frame) if self.film is not None else frame

    def doodles(self, versions_of, seed_key: int) -> Doodle:
        """A doodle in VERSIONS hand-drawn versions: versions_of(rng) makes one version's marks."""
        return Doodle([versions_of(self.rng(seed_key, v)) for v in range(VERSIONS)])

    def draw_items(self, cv: Canvas, items: list[dict], i: int, pulse: float = 0.06, spin: float = 0.08) -> None:
        """Draw placed doodles. Each item: doodle, pos, and optionally phase, rot, scale, start.

        They breathe (pulse), rock a little (spin) and boil through their hand-drawn versions.
        """
        v, t = self.version(i), i / self.fps
        for n, it in enumerate(items):
            if it.get("pos") is None:
                continue
            ph = it.get("phase", n * 1.7)
            scale = it.get("scale", 1.0) * (1 + pulse * np.sin(2 * np.pi * 0.7 * t + ph))
            rot = it.get("rot", 0.0) + spin * np.sin(2 * np.pi * 0.45 * t + 1.3 * ph)
            it["doodle"].draw(cv, v, it["pos"], scale, rot, self.reveal(i, it.get("start", 2 + 0.6 * n)))

    def version(self, i: int) -> int:
        """Which hand-drawn version frame i shows."""
        if self.boil_fps <= 0:
            return 0
        return int(i * self.boil_fps / self.fps + 1e-6) % VERSIONS

    def rng(self, *keys: int) -> np.random.Generator:
        """A random generator that is the same every run for the same seed and keys."""
        return np.random.default_rng([self.seed, *(int(k) & 0x7FFFFFFF for k in keys)])

    def reveal(self, i: int, start: float = 0.0) -> float:
        """Draw-on: how much of a doodle that starts at frame `start` is drawn at frame i (0-1)."""
        if not self.draw_on:
            return 1.0
        p = float(np.clip((i - start + 1) / DRAW_FRAMES, 0, 1))
        return 1 - (1 - p) ** 2  # fast at first, slowing at the end, like a hand

    def draw(self, i: int, mask_half: np.ndarray, view=None, people=None, frame=None, alpha=None) -> Canvas:
        raise NotImplementedError


class Smooth:
    """Calms down jumpy values (positions, sizes, angles) from frame to frame."""

    def __init__(self, keep: float = 0.7):
        self.keep = keep
        self.value = None

    def __call__(self, x):
        if x is None:
            return self.value
        x = np.asarray(x, np.float64)
        if self.value is None or np.shape(self.value) != np.shape(x):
            self.value = x
        else:
            self.value = self.keep * self.value + (1 - self.keep) * x
        return self.value


class HeadTracker:
    """The main person's head, smoothed: centre, radius and tilt. Falls back to the mask when needed."""

    def __init__(self, keep: float = 0.7):
        self.c, self.r, self.a = Smooth(keep), Smooth(keep), Smooth(keep)
        self.person = None

    def update(self, people, mask_half=None, frame_wh=None):
        from ..people import guess_from_mask

        p = people[0] if people else None
        if p is None and mask_half is not None and frame_wh is not None:
            p = guess_from_mask(mask_half, frame_wh)
        if p is not None:
            self.person = p
            self.c(p.head)
            self.r(p.radius)
            self.a(p.angle)
        return self.ready

    @property
    def ready(self) -> bool:
        return self.c.value is not None

    @property
    def center(self) -> np.ndarray:
        return np.asarray(self.c.value, np.float32)

    @property
    def radius(self) -> float:
        return float(self.r.value)

    @property
    def angle(self) -> float:
        return float(self.a.value)


class Tracker:
    """Follows the person: a smoothed box around them, and spots just outside them."""

    def __init__(self, w: int):
        self.w = w
        self.box = None  # smoothed (centre x, centre y, half width, half height), frame pixels

    def update(self, mask_half: np.ndarray) -> bool:
        ys, xs = np.nonzero(mask_half > 127)
        if len(xs) < 50:
            return False
        sc = self.w / mask_half.shape[1]
        x0, x1 = np.percentile(xs, [3, 97]) * sc
        y0, y1 = np.percentile(ys, [3, 97]) * sc
        cur = np.array([(x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2])
        self.box = cur if self.box is None else 0.5 * self.box + 0.5 * cur
        return True

    def walk_out(self, start, angle: float, dist: np.ndarray, gap: float, radius: float):
        """Walk from `start` (frame pixels) in direction `angle` until `gap` (mask pixels) clear of the person.

        Returns the spot in frame pixels, or None when the doodle (of `radius` px) would leave the frame.
        """
        h2, w2 = dist.shape
        sc = self.w / w2
        r_half = radius / sc
        target = gap + r_half
        start = np.asarray(start, np.float64) / sc
        step = np.array([np.cos(angle), np.sin(angle)])
        for s in np.arange(0, 1.5 * max(w2, h2), 2.0):
            x, y = start + step * s
            if not (r_half <= x < w2 - r_half and r_half <= y < h2 - r_half):
                return None
            if dist[int(y), int(x)] >= target:
                return np.array([x, y]) * sc
        return None


def circle_points(r: float, n: int = 24, rng=None, jitter: float = 0.0) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    p = np.stack([r * np.cos(a), r * np.sin(a)], 1)
    if rng is not None and jitter:
        p += rng.normal(0, jitter, p.shape)
    return p.astype(np.float32)

