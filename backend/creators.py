"""Who made each video: name, email, time, settings and a copy of the photo.

Saved to DATA_DIR/creators.jsonl, one JSON line per video, and photos to DATA_DIR/photos
(on the server: a Docker volume, so they survive updates). Only readable through the admin
endpoints, with ADMIN_KEY. Without ADMIN_KEY they are still saved, but nobody can read them
through the API.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
ADMIN_KEY = os.environ.get("ADMIN_KEY", "").strip()

_FILE = DATA_DIR / "creators.jsonl"
PHOTOS_DIR = DATA_DIR / "photos"
PHOTO_NAME = re.compile(r"^[0-9a-f]{32}\.(jpg|jpeg|png|webp)$")  # only names we made ourselves
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_lock = threading.Lock()


def clean_name(name: str) -> str:
    return " ".join(name.split())[:80]


def valid_email(email: str) -> bool:
    return len(email) <= 254 and bool(_EMAIL_RE.match(email))


def keep_photo(src: Path, job_id: str) -> str | None:
    """Copy an uploaded photo into PHOTOS_DIR. Returns its file name, or None if it could not be kept."""
    name = job_id + src.suffix.lower()
    if not PHOTO_NAME.match(name):
        return None
    try:
        PHOTOS_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, PHOTOS_DIR / name)
    except OSError:
        return None
    return name


def photo_path(name: str) -> Path | None:
    """The saved photo with this name, or None. Names are checked, so no other file can be read."""
    if not PHOTO_NAME.match(name):
        return None
    path = PHOTOS_DIR / name
    return path if path.is_file() else None


def save(name: str, email: str, style: str, motion: str, photo: str | None = None) -> None:
    record = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "name": name, "email": email,
              "style": style, "motion": motion, "photo": photo}
    with _lock:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load() -> list[dict]:
    """All records, newest first."""
    if not _FILE.exists():
        return []
    with _lock, open(_FILE, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return rows[::-1]


def is_admin(key: str | None) -> bool:
    return bool(ADMIN_KEY) and key is not None and secrets.compare_digest(key.encode(), ADMIN_KEY.encode())
