"""The two pipelines: photo -> 3D clip -> doodles, and video -> doodles."""
from __future__ import annotations

import gc
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .depth import DepthEstimator
from .helpers import composite
from .media import DoodlifyError, VideoWriter, extract_frames, has_audio, kind_of, load_photo, require_ffmpeg
from .segment import PersonSegmenter, clean_mask, subject_from_depth
from .spatial import LOOPING, MOTIONS, Scene
from .styles import STYLES

Progress = Callable[[float, str], None]
Log = Callable[[str], None]


@dataclass
class Settings:
    style: str = "crayon"     # crayon (one person) or paint (groups)
    motion: str = "push"      # photos only: push, orbit or sway
    duration: float = 3.0     # photos only: clip length in seconds
    fps: float = 24
    crowd: bool = False       # find small people in groups more carefully (slower)
    seconds: float | None = None  # videos only: process just the first N seconds
    device: str = "auto"      # auto, cpu or gpu
    keep: bool = False        # videos only: keep the temporary frame files

    def check(self) -> None:
        if self.style not in STYLES:
            raise DoodlifyError(f"Unknown style '{self.style}'. Use one of: {', '.join(STYLES)}.")
        if self.motion not in MOTIONS:
            raise DoodlifyError(f"Unknown camera move '{self.motion}'. Use one of: {', '.join(MOTIONS)}.")


def output_name(src: Path) -> str:
    return f"{src.stem}_doodled.mp4"


def process_file(src: Path, out_dir: Path, settings: Settings, progress: Progress | None = None,
                 log: Log = print) -> Path:
    """Doodle one photo or video and return the path of the finished mp4 in out_dir."""
    settings.check()
    require_ffmpeg()
    progress = progress or (lambda _f, _m: None)
    dst = out_dir / output_name(src)
    kind = kind_of(src)
    if kind == "photo":
        _photo(src, dst, settings, progress, log)
    elif kind == "video":
        _video(src, dst, settings, progress, log)
    else:
        raise DoodlifyError(f"{src.name} is not a photo or video Doodlify can read.")
    progress(1.0, "Done")
    return dst


def _photo(src: Path, dst: Path, s: Settings, progress: Progress, log: Log) -> None:
    progress(0.0, "Opening the photo")
    img = load_photo(src)
    h, w = img.shape[:2]

    # The two models run one after the other and are freed straight away to keep memory low.
    progress(0.03, "Finding people")
    soft = clean_mask(PersonSegmenter(s.device, log).mask(img, crowd=s.crowd or s.style == "paint"))
    gc.collect()
    progress(0.12, "Measuring depth")
    depth = DepthEstimator(s.device, log).predict(img)
    gc.collect()
    if soft.max() < 0.5:
        log("No person found, so the closest object is used as the subject.")
        soft = subject_from_depth(depth)

    progress(0.2, "Building the 3D scene")
    scene = Scene(img, soft, depth, s.motion)
    painter = STYLES[s.style](w, h, s.fps)
    n = max(2, int(round(s.duration * s.fps)))
    with VideoWriter(dst, w, h, s.fps) as writer:
        for i in range(n):
            t = i / n if s.motion in LOOPING else i / (n - 1)  # looping moves must not repeat the first frame
            frame, alpha, view = scene.render(t)
            mask_half = cv2.resize(alpha, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
            writer.write(composite(frame, painter.draw(i, mask_half, view), alpha))
            progress(0.22 + 0.76 * (i + 1) / n, "Drawing doodles")


def _video(src: Path, dst: Path, s: Settings, progress: Progress, log: Log) -> None:
    tmp = Path(tempfile.mkdtemp(prefix="doodlify_"))
    try:
        progress(0.0, "Reading the video")
        frames = extract_frames(src, tmp, s.fps, s.seconds)
        first = cv2.imread(str(frames[0]))
        h, w = first.shape[0] // 2 * 2, first.shape[1] // 2 * 2  # the encoder needs even sizes
        masks = _video_masks(frames, w, h, s, progress, log)

        painter = STYLES[s.style](w, h, s.fps)
        audio = src if has_audio(src) else None
        with VideoWriter(dst, w, h, s.fps, audio_from=audio, seconds=s.seconds) as writer:
            for i, f in enumerate(frames):
                img = cv2.imread(str(f))[:h, :w]
                full = cv2.resize(masks[i], (w, h), interpolation=cv2.INTER_LINEAR)
                writer.write(composite(img, painter.draw(i, masks[i], None), full))
                progress(0.6 + 0.38 * (i + 1) / len(frames), "Drawing doodles")
    finally:
        if s.keep:
            log(f"Temporary files kept in {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


def _video_masks(frames: list[Path], w: int, h: int, s: Settings, progress: Progress, log: Log) -> list[np.ndarray]:
    """Find people in every frame at half resolution, smoothed over time."""
    seg = PersonSegmenter(s.device, log)
    n = len(frames)
    # Crowd mode on a CPU is slow: do every other frame and blend the neighbours for the rest.
    skip = s.crowd and not seg.on_gpu
    todo = sorted(set(range(0, n, 2)) | {n - 1}) if skip else range(n)
    masks: dict[int, np.ndarray] = {}
    prev = None
    for c, i in enumerate(todo):
        img = cv2.imread(str(frames[i]))[:h, :w]
        soft = seg.mask(cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_AREA), s.crowd)
        soft = soft if prev is None else 0.55 * soft + 0.45 * prev
        prev = soft
        masks[i] = (clean_mask(soft) * 255).astype(np.uint8)
        progress(0.03 + 0.55 * (c + 1) / len(todo), "Finding people")
    del seg
    gc.collect()
    for i in range(n):
        if i not in masks:
            masks[i] = ((masks[i - 1].astype(np.uint16) + masks[i + 1]) // 2).astype(np.uint8)
    return [masks[i] for i in range(n)]
