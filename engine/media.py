"""ffmpeg helpers: read video frames, write the finished mp4."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}


class DoodlifyError(Exception):
    """An error with a message that is safe and useful to show to a non-technical user."""


def require_ffmpeg() -> None:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise DoodlifyError("ffmpeg is not installed. See Step 1 in the README.")


def kind_of(path: Path) -> str | None:
    ext = path.suffix.lower()
    if ext in IMAGE_EXTS:
        return "photo"
    if ext in VIDEO_EXTS:
        return "video"
    return None


def has_audio(path: Path) -> bool:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    try:
        return bool(json.loads(out.stdout or "{}").get("streams"))
    except json.JSONDecodeError:
        return False


def duration_of(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True,
    )
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def extract_frames(src: Path, out_dir: Path, fps: float, seconds: float | None) -> list[Path]:
    """Extract frames as JPEGs. Landscape: width at most 1280. Portrait: width at most 1080."""
    out_dir.mkdir(parents=True, exist_ok=True)
    vf = f"fps={fps},scale='if(gt(iw,ih),min(1280,iw),min(1080,iw))':-2"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src)]
    if seconds:
        cmd += ["-t", str(seconds)]
    cmd += ["-vf", vf, "-q:v", "2", str(out_dir / "%05d.jpg")]
    res = subprocess.run(cmd, capture_output=True, text=True)
    frames = sorted(out_dir.glob("*.jpg"))
    if res.returncode != 0 or not frames:
        raise DoodlifyError(f"Could not read the video {src.name}. Is it a normal video file?")
    return frames


def load_photo(path: Path, max_side: int = 1280) -> np.ndarray:
    # IMREAD_COLOR also applies the phone's EXIF rotation.
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise DoodlifyError(
            f"Could not open the photo {path.name}. Use a JPG or PNG (iPhone HEIC photos: export them as JPG first)."
        )
    h, w = img.shape[:2]
    s = min(1.0, max_side / max(h, w))
    nw, nh = int(w * s) // 2 * 2, int(h * s) // 2 * 2  # even sizes for the video encoder
    return cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA) if (nw, nh) != (w, h) else img


class VideoWriter:
    """Pipe raw frames into ffmpeg and get an mp4 (H.264) that plays everywhere."""

    def __init__(self, dst: Path, w: int, h: int, fps: float, audio_from: Path | None = None,
                 seconds: float | None = None):
        dst.parent.mkdir(parents=True, exist_ok=True)
        cmd = ["ffmpeg", "-v", "error", "-y",
               "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-"]
        if audio_from is not None:
            if seconds:
                cmd += ["-t", str(seconds)]
            cmd += ["-i", str(audio_from), "-map", "0:v", "-map", "1:a:0?", "-c:a", "aac", "-shortest"]
        cmd += ["-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", str(dst)]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    def write(self, frame: np.ndarray) -> None:
        self.proc.stdin.write(np.ascontiguousarray(frame).tobytes())

    def __enter__(self) -> VideoWriter:
        return self

    def __exit__(self, exc_type, _exc, _tb) -> None:
        if exc_type is not None:  # something failed while drawing: stop ffmpeg, keep the real error
            self.proc.kill()
            self.proc.wait()
            return
        self.proc.stdin.close()
        err = self.proc.stderr.read().decode(errors="replace")
        if self.proc.wait() != 0:
            raise DoodlifyError(f"Saving the video failed: {err.strip()[-300:]}")
