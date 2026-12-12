"""Who made each video: name, email, time and settings, one JSON line per video.

Saved to DATA_DIR/creators.jsonl (on the server: a Docker volume, so it survives updates).
Only readable through the admin endpoint, with ADMIN_KEY. Without ADMIN_KEY the list is
still saved, but nobody can read it through the API.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
ADMIN_KEY = os.environ.get("ADMIN_KEY", "").strip()

_FILE = DATA_DIR / "creators.jsonl"
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_lock = threading.Lock()


def clean_name(name: str) -> str:
    return " ".join(name.split())[:80]


def valid_email(email: str) -> bool:
    return len(email) <= 254 and bool(_EMAIL_RE.match(email))


def save(name: str, email: str, style: str, motion: str) -> None:
    record = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "name": name, "email": email,
              "style": style, "motion": motion}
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
