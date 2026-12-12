"""Doodle assets: hand-drawn SVG or PNG doodles (stars, hearts, spirals, ...) that styles can place.

Put .svg or .png files in engine/assets/doodles/ (or a folder named by DOODLIFY_ASSETS).

SVG: paths (with curves), polylines, polygons, lines, circles, ellipses and rects are read; transforms
are not. Colours are only used as roles, so a palette can recolour every doodle:
  * dark (near black)   -> ink, the outline colour
  * light (near white)  -> white, for shine marks
  * anything else       -> the doodle's main colour, picked from the palette
A doodle with no coloured fill (just lines) is drawn in the main colour.

PNG: the transparency is the shape (or, without transparency, dark lines on light paper),
and the whole doodle takes the main colour.
"""
from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

DOODLES_DIR = Path(os.environ.get("DOODLIFY_ASSETS", Path(__file__).resolve().parent / "doodles"))

_NUM = r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?"
_TOKEN = re.compile(rf"([MmLlHhVvCcSsQqTtAaZz])|({_NUM})")
_NAMED = {"black": "#000000", "white": "#ffffff", "red": "#ff0000", "blue": "#0000ff", "green": "#008000",
          "yellow": "#ffff00", "orange": "#ffa500", "pink": "#ffc0cb", "purple": "#800080", "gray": "#808080",
          "grey": "#808080"}


@dataclass
class Part:
    """One shape of a doodle, in units where the doodle spans -1..1."""

    pts: np.ndarray
    closed: bool
    fill: str | None = None     # role: main, ink or white (None = not filled)
    stroke: str | None = None
    width: float = 0.0          # stroke width, same units as pts


@dataclass
class Asset:
    name: str
    parts: list[Part] = field(default_factory=list)
    image: np.ndarray | None = None  # PNG doodles: coverage 0-1, square

    @property
    def lines_only(self) -> bool:
        return self.image is None and not any(p.fill == "main" for p in self.parts)


def _role(color: str | None) -> str | None:
    if color is None:
        return None
    c = color.strip().lower()
    if c in ("none", "transparent", ""):
        return None
    c = _NAMED.get(c, c)
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", c)
    if not m:
        rgb = re.fullmatch(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", c)
        if not rgb:
            return "main"
        r, g, b = (int(x) / 255 for x in rgb.groups())
    else:
        h = m.group(1)
        h = "".join(ch * 2 for ch in h) if len(h) == 3 else h
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return "ink" if lum < 0.2 else "white" if lum > 0.88 and max(r, g, b) - min(r, g, b) < 0.1 else "main"


def _bezier(p0, p1, p2, p3=None, n: int = 14) -> np.ndarray:
    t = np.linspace(0, 1, n)[1:, None]
    if p3 is None:  # quadratic
        return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def parse_path(d: str) -> list[tuple[np.ndarray, bool]]:
    """SVG path data -> list of (points, closed). Arcs are drawn as straight lines."""
    toks = [(c, float(n) if n else None) for c, n in _TOKEN.findall(d)]
    subpaths: list[tuple[np.ndarray, bool]] = []
    cur: list[np.ndarray] = []
    pos = np.zeros(2)
    start = np.zeros(2)
    last_ctrl = None
    cmd = None
    i = 0

    def nums(k):
        nonlocal i
        vals = []
        while len(vals) < k and i < len(toks) and toks[i][0] == "":
            vals.append(toks[i][1])
            i += 1
        if len(vals) < k:
            raise ValueError("bad path data")
        return vals

    def finish(closed):
        nonlocal cur
        if len(cur) >= 2:
            subpaths.append((np.array(cur, np.float32), closed))
        cur = []

    while i < len(toks):
        if toks[i][0]:
            cmd = toks[i][0]
            i += 1
            if cmd in "Zz":
                finish(True)
                pos = start.copy()
                last_ctrl = None
                continue
        if cmd is None:
            raise ValueError("path must start with a command")
        rel = cmd.islower()
        base = pos if rel else np.zeros(2)
        c = cmd.upper()
        if c == "M":
            finish(False)
            pos = base + nums(2)
            start = pos.copy()
            cur = [pos.copy()]
            cmd = "l" if rel else "L"  # extra pairs after a move are lines
            last_ctrl = None
        elif c == "L":
            pos = base + nums(2)
            cur.append(pos.copy())
            last_ctrl = None
        elif c == "H":
            x = nums(1)[0]
            pos = np.array([pos[0] + x if rel else x, pos[1]])
            cur.append(pos.copy())
            last_ctrl = None
        elif c == "V":
            y = nums(1)[0]
            pos = np.array([pos[0], pos[1] + y if rel else y])
            cur.append(pos.copy())
            last_ctrl = None
        elif c in "CS":
            if c == "C":
                v = nums(6)
                p1, p2, p3 = base + v[0:2], base + v[2:4], base + v[4:6]
            else:
                v = nums(4)
                p1 = 2 * pos - last_ctrl if last_ctrl is not None else pos.copy()
                p2, p3 = base + v[0:2], base + v[2:4]
            cur.extend(_bezier(pos, p1, p2, p3))
            last_ctrl, pos = p2, p3
        elif c in "QT":
            if c == "Q":
                v = nums(4)
                p1, p2 = base + v[0:2], base + v[2:4]
            else:
                p1 = 2 * pos - last_ctrl if last_ctrl is not None else pos.copy()
                p2 = base + nums(2)
            cur.extend(_bezier(pos, p1, p2))
            last_ctrl, pos = p1, p2
        elif c == "A":
            v = nums(7)
            pos = base + v[5:7]
            cur.append(pos.copy())
            last_ctrl = None
        if not cur:
            cur = [pos.copy()]
    finish(False)
    return subpaths


def _style(el, inherited: dict) -> dict:
    st = dict(inherited)
    for key in ("fill", "stroke", "stroke-width"):
        if el.get(key) is not None:
            st[key] = el.get(key)
    for item in (el.get("style") or "").split(";"):
        if ":" in item:
            k, v = item.split(":", 1)
            if k.strip() in ("fill", "stroke", "stroke-width"):
                st[k.strip()] = v.strip()
    return st


def _shapes(el) -> list[tuple[np.ndarray, bool]]:
    tag = el.tag.split("}")[-1]
    f = lambda k, d=0.0: float(el.get(k, d))  # noqa: E731
    if tag == "path":
        return parse_path(el.get("d", ""))
    if tag in ("polyline", "polygon"):
        v = [float(x) for x in re.findall(_NUM, el.get("points", ""))]
        pts = np.array(v[: len(v) // 2 * 2], np.float32).reshape(-1, 2)
        return [(pts, tag == "polygon")] if len(pts) >= 2 else []
    if tag == "line":
        return [(np.float32([[f("x1"), f("y1")], [f("x2"), f("y2")]]), False)]
    if tag in ("circle", "ellipse"):
        rx = f("r") if tag == "circle" else f("rx")
        ry = f("r") if tag == "circle" else f("ry")
        a = np.linspace(0, 2 * np.pi, 36, endpoint=False)
        return [(np.stack([f("cx") + rx * np.cos(a), f("cy") + ry * np.sin(a)], 1).astype(np.float32), True)]
    if tag == "rect":
        x, y, w, h = f("x"), f("y"), f("width"), f("height")
        return [(np.float32([[x, y], [x + w, y], [x + w, y + h], [x, y + h]]), True)]
    return []


def load_svg(path: Path) -> Asset:
    root = ET.parse(path).getroot()
    vb = [float(x) for x in re.findall(_NUM, root.get("viewBox", ""))]
    if len(vb) != 4:
        w = float(re.findall(_NUM, root.get("width", "100"))[0])
        h = float(re.findall(_NUM, root.get("height", "100"))[0])
        vb = [0, 0, w, h]
    cx, cy, half = vb[0] + vb[2] / 2, vb[1] + vb[3] / 2, max(vb[2], vb[3]) / 2
    asset = Asset(path.stem)

    def walk(el, inherited):
        st = _style(el, inherited)
        for pts, closed in _shapes(el):
            fill = _role(st.get("fill", "#000"))  # SVG fills black unless told otherwise
            stroke = _role(st.get("stroke"))
            sw = float(re.findall(_NUM, st.get("stroke-width", "1"))[0])
            unit_pts = ((pts - [cx, cy]) / half).astype(np.float32)
            asset.parts.append(Part(unit_pts, closed or fill is not None, fill if len(pts) >= 3 else None,
                                    stroke, sw / half))
        for child in el:
            walk(child, st)

    walk(root, {})
    asset.parts = [p for p in asset.parts if p.fill or (p.stroke and p.width > 0)]
    if not asset.parts:
        raise ValueError(f"{path.name}: no shapes found")
    return asset


def load_png(path: Path) -> Asset:
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(f"{path.name}: could not read")
    if img.ndim == 3 and img.shape[2] == 4:
        cover = img[:, :, 3].astype(np.float32) / 255
    else:  # dark lines on light paper
        gray = img if img.ndim == 2 else cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY)
        cover = np.clip((200 - gray.astype(np.float32)) / 120, 0, 1)
    ys, xs = np.nonzero(cover > 0.05)
    if not len(xs):
        raise ValueError(f"{path.name}: empty")
    cover = cover[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = cover.shape
    n = max(h, w) + 4  # pad to a square so it can turn freely
    sq = np.zeros((n, n), np.float32)
    sq[(n - h) // 2:(n - h) // 2 + h, (n - w) // 2:(n - w) // 2 + w] = cover
    if n > 512:
        sq = cv2.resize(sq, (512, 512), interpolation=cv2.INTER_AREA)
    return Asset(path.stem, image=sq)


@lru_cache(maxsize=4)
def load_assets(folder: str | None = None) -> tuple[Asset, ...]:
    """All doodles in the folder, sorted by name. Files that cannot be read are skipped."""
    base = Path(folder) if folder else DOODLES_DIR
    out = []
    for f in sorted(base.glob("*")):
        try:
            if f.suffix.lower() == ".svg":
                out.append(load_svg(f))
            elif f.suffix.lower() == ".png":
                out.append(load_png(f))
        except (ValueError, ET.ParseError, IndexError) as e:
            print(f"Skipping doodle {f.name}: {e}")
    return tuple(out)

