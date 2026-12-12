#!/usr/bin/env python3
"""Doodlify: put photos or videos in the `input` folder, get doodled videos in the `output` folder.

Photos first become a 3-second 3D-looking clip, then get doodled.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from engine import MOTIONS, STYLES, DoodlifyError, Settings, kind_of, output_name, process_file  # noqa: E402
from engine.media import require_ffmpeg  # noqa: E402

STYLE_CHOICES = [("crayon", "Crayon - best for one person"), ("paint", "Paint  - best for a group")]
MOTION_CHOICES = [("push", "Push in - slowly moves closer"),
                  ("orbit", "Orbit   - circles around (loops nicely)"),
                  ("sway", "Sway    - gently moves left and right")]


def ask(question: str, choices: list[tuple[str, str]]) -> str:
    print(question)
    for n, (_, label) in enumerate(choices, 1):
        print(f"  {n}) {label}")
    while True:
        answer = input(f"Type a number (1-{len(choices)}) and press Enter: ").strip()
        if answer.isdigit() and 1 <= int(answer) <= len(choices):
            return choices[int(answer) - 1][0]
        print("Sorry, that is not one of the choices.")


def progress_bar(fraction: float, message: str) -> None:
    filled = int(fraction * 30)
    print(f"\r  [{'#' * filled}{'.' * (30 - filled)}] {int(fraction * 100):3d}%  {message:<24}", end="", flush=True)


def find_files(inp: Path) -> list[Path]:
    if inp.is_file():
        return [inp]
    inp.mkdir(parents=True, exist_ok=True)
    files = []
    for f in sorted(inp.iterdir()):
        if not f.is_file() or f.name.startswith("."):
            continue
        if kind_of(f):
            files.append(f)
        else:
            print(f"Skipping {f.name} (not a photo or video).")
    return files


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Turn photos and videos into doodled videos.")
    ap.add_argument("--input", type=Path, default=ROOT / "input", help="folder of photos/videos, or one file")
    ap.add_argument("--output", type=Path, default=ROOT / "output", help="folder for the finished videos")
    ap.add_argument("--style", choices=list(STYLES), help="crayon (one person) or paint (groups)")
    ap.add_argument("--motion", choices=list(MOTIONS), help="camera move for photos")
    ap.add_argument("--duration", type=float, default=3.0, help="length of the clip made from a photo, in seconds")
    ap.add_argument("--crowd", action="store_true", help="find people in groups more carefully (slower)")
    ap.add_argument("--fps", type=float, default=24)
    ap.add_argument("--seconds", type=float, help="videos: only do the first N seconds")
    ap.add_argument("--device", choices=["auto", "cpu", "gpu"], default="auto")
    ap.add_argument("--keep", action="store_true", help="keep the temporary frame files")
    ap.add_argument("--force", action="store_true", help="redo files that already have a result")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    try:
        require_ffmpeg()
    except DoodlifyError as e:
        print(e)
        return 1

    files = find_files(args.input)
    if not files:
        print(f"No photos or videos found.\nPut some in this folder and run Doodlify again:\n  {args.input}")
        return 1
    args.output.mkdir(parents=True, exist_ok=True)

    # Ask only when someone is at the keyboard and did not choose on the command line.
    interactive = sys.stdin.isatty()
    style = args.style or (ask("\nWhich style?", STYLE_CHOICES) if interactive else "crayon")
    has_photos = any(kind_of(f) == "photo" for f in files)
    motion = args.motion or (ask("\nHow should the camera move in photos?", MOTION_CHOICES)
                             if interactive and has_photos else "push")
    settings = Settings(style=style, motion=motion, duration=args.duration, fps=args.fps, crowd=args.crowd,
                        seconds=args.seconds, device=args.device, keep=args.keep)

    print(f"\nFound {len(files)} file(s). Style: {style}.\n")
    made, failed = 0, 0
    for n, src in enumerate(files, 1):
        dst = args.output / output_name(src)
        if dst.exists() and dst.stat().st_mtime > src.stat().st_mtime and not args.force:
            print(f"[{n}/{len(files)}] {src.name}: already done, skipping (use --force to redo).")
            continue
        what = "photo -> 3D clip" if kind_of(src) == "photo" else "video"
        print(f"[{n}/{len(files)}] {src.name} ({what})")
        start = time.time()
        try:
            process_file(src, args.output, settings, progress=progress_bar, log=lambda m: print(f"\n  {m}"))
            print(f"\n  Saved {dst.name} ({time.time() - start:.0f} s)\n")
            made += 1
        except DoodlifyError as e:
            print(f"\n  Problem: {e}\n")
            failed += 1
        except KeyboardInterrupt:
            print("\nStopped.")
            return 130

    print(f"Done! {made} made, {failed} with problems.\nYour videos are in:\n  {args.output}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
