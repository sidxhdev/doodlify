"""Doodlify web API (FastAPI).

Upload a photo or video, then poll the job until the doodled video is ready.

    POST /api/jobs               multipart form: file, name, email, style, motion, crowd  -> job
    GET  /api/jobs/{id}          job status and progress
    GET  /api/jobs/{id}/result   the finished mp4 (add ?download=1 to save it as a file)
    GET  /api/options            upload limits and the styles this server can draw
    GET  /api/health             for Render's health check
    GET  /api/admin/creators     who made videos (needs the X-Admin-Key header = ADMIN_KEY)
    GET  /api/admin/photos/{name}  a saved photo from that list (same header)

Jobs run one at a time in a background thread (see WORKERS) and are kept in memory;
uploads and results are deleted after JOB_TTL_SECONDS.
"""
from __future__ import annotations

import logging
import os
import shutil
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import MOTIONS, STYLES, DoodlifyError, Settings, kind_of, process_file  # noqa: E402
from engine.media import duration_of  # noqa: E402
from engine.people import mediapipe_available  # noqa: E402
from engine.models import ensure_all  # noqa: E402

try:  # works both as `backend.app` (uvicorn) and from inside backend/
    from backend import creators  # noqa: E402
except ImportError:
    import creators  # type: ignore[no-redef]  # noqa: E402

log = logging.getLogger("doodlify")
logging.basicConfig(level=logging.INFO)


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default).strip()


JOBS_DIR = Path(_env("JOBS_DIR", str(Path(tempfile.gettempdir()) / "doodlify_jobs")))
MAX_UPLOAD_MB = int(_env("MAX_UPLOAD_MB", "50"))
MAX_VIDEO_SECONDS = float(_env("MAX_VIDEO_SECONDS", "10"))
JOB_TTL_SECONDS = int(_env("JOB_TTL_SECONDS", "3600"))
WORKERS = int(_env("WORKERS", "1"))  # each job needs about 500 MB of memory
DEVICE = _env("DEVICE", "auto")
ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in _env("ALLOWED_ORIGINS", "*").split(",") if o.strip()]


@dataclass
class Job:
    id: str
    kind: str  # photo or video
    settings: Settings
    src: Path
    dir: Path
    created: float
    status: str = "queued"  # queued, running, done, error
    progress: float = 0.0
    message: str = "Waiting in line"
    result: Path | None = None

    def public(self) -> dict:
        out = {"id": self.id, "status": self.status, "progress": self.progress, "message": self.message,
               "kind": self.kind}
        if self.status == "queued":
            out["ahead"] = sum(1 for j in list(jobs.values())
                               if j.status in ("queued", "running") and j.created < self.created)
        if self.status == "done":
            out["result_url"] = f"/api/jobs/{self.id}/result"
            out["download_url"] = f"/api/jobs/{self.id}/result?download=1"
        return out


jobs: dict[str, Job] = {}
pool = ThreadPoolExecutor(max_workers=WORKERS)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    # Fetch the models now if they are missing, so the first visitor does not wait for it.
    threading.Thread(target=ensure_all, kwargs={"log": log.info}, daemon=True).start()
    yield
    pool.shutdown(wait=False, cancel_futures=True)


app = FastAPI(title="Doodlify API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET", "POST"],
                   allow_headers=["*"])


def _delete_old_jobs() -> None:
    cutoff = time.time() - JOB_TTL_SECONDS
    for job in list(jobs.values()):
        if job.created < cutoff and job.status in ("done", "error"):
            jobs.pop(job.id, None)
            shutil.rmtree(job.dir, ignore_errors=True)


def _run(job: Job) -> None:
    job.status, job.message = "running", "Starting"

    def progress(fraction: float, message: str) -> None:
        job.progress, job.message = round(fraction, 3), message

    try:
        if job.kind == "video" and duration_of(job.src) > MAX_VIDEO_SECONDS:
            job.settings.seconds = MAX_VIDEO_SECONDS
        job.result = process_file(job.src, job.dir, job.settings, progress=progress, log=log.info)
        job.status, job.progress, job.message = "done", 1.0, "Done"
    except DoodlifyError as e:
        job.status, job.message = "error", str(e)
    except Exception:
        log.exception("job %s failed", job.id)
        job.status, job.message = "error", "Something went wrong while making your video. Please try another file."
    finally:
        job.src.unlink(missing_ok=True)


async def _save_upload(file: UploadFile, dst: Path) -> None:
    size, limit = 0, MAX_UPLOAD_MB * 1024 * 1024
    with open(dst, "wb") as out:
        while chunk := await file.read(1 << 20):
            size += len(chunk)
            if size > limit:
                raise HTTPException(413, f"That file is too big. The limit is {MAX_UPLOAD_MB} MB.")
            out.write(chunk)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


def available_styles() -> list[str]:
    """Styles this server can draw: ones that need face landmarks only when MediaPipe is installed."""
    landmarks = mediapipe_available()
    return [name for name, cls in STYLES.items() if landmarks or not cls.NEEDS_LANDMARKS]


@app.get("/api/options")
def options() -> dict:
    return {"max_upload_mb": MAX_UPLOAD_MB, "max_video_seconds": MAX_VIDEO_SECONDS,
            "styles": available_styles()}


@app.post("/api/jobs", status_code=202)
async def create_job(file: UploadFile, style: Annotated[str, Form()] = "crayon",
                     motion: Annotated[str, Form()] = "push", crowd: Annotated[bool, Form()] = False,
                     name: Annotated[str, Form()] = "", email: Annotated[str, Form()] = "") -> dict:
    _delete_old_jobs()
    name, email = creators.clean_name(name), email.strip()
    if not name:
        raise HTTPException(400, "Please enter your name.")
    if not creators.valid_email(email):
        raise HTTPException(400, "Please enter a valid email address.")
    if style not in available_styles():
        raise HTTPException(400, f"Unknown style. Choose one of: {', '.join(available_styles())}.")
    if motion not in MOTIONS:
        raise HTTPException(400, f"Unknown camera move. Choose one of: {', '.join(MOTIONS)}.")
    ext = Path(file.filename or "").suffix.lower()
    kind = kind_of(Path("upload" + ext))
    if kind is None:
        if ext in (".heic", ".heif"):
            raise HTTPException(415, "iPhone HEIC photos are not supported yet. Please save the photo as JPG first.")
        raise HTTPException(415, "Please upload a photo (JPG, PNG, WEBP) or a video (MP4, MOV, WEBM).")

    job_id = uuid.uuid4().hex
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True)
    src = job_dir / ("upload" + ext)
    try:
        await _save_upload(file, src)
    except HTTPException:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise

    job = Job(id=job_id, kind=kind, settings=Settings(style=style, motion=motion, crowd=crowd, device=DEVICE),
              src=src, dir=job_dir, created=time.time())
    jobs[job_id] = job
    photo = creators.keep_photo(src, job_id) if kind == "photo" else None
    creators.save(name, email, style, motion, photo)
    pool.submit(_run, job)
    return job.public()


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "This job was not found. It may have expired; please upload again.")
    return job.public()


@app.get("/api/jobs/{job_id}/result")
def get_result(job_id: str, download: bool = False) -> FileResponse:
    job = jobs.get(job_id)
    if job is None or job.status != "done" or job.result is None or not job.result.exists():
        raise HTTPException(404, "The video is not ready (or has expired).")
    if download:
        return FileResponse(job.result, media_type="video/mp4", filename="doodlify.mp4")
    return FileResponse(job.result, media_type="video/mp4")


def _check_admin(key: str | None) -> None:
    if not creators.ADMIN_KEY:
        raise HTTPException(404, "Not found")  # admin page switched off: look like it does not exist
    if not creators.is_admin(key):
        raise HTTPException(401, "Wrong admin key.")


@app.get("/api/admin/creators")
def list_creators(x_admin_key: Annotated[str | None, Header()] = None) -> dict:
    _check_admin(x_admin_key)
    rows = creators.load()
    return {"count": len(rows), "creators": rows}


@app.get("/api/admin/photos/{name}")
def get_photo(name: str, x_admin_key: Annotated[str | None, Header()] = None) -> FileResponse:
    _check_admin(x_admin_key)
    path = creators.photo_path(name)
    if path is None:
        raise HTTPException(404, "This photo was not found.")
    return FileResponse(path, headers={"Cache-Control": "private, no-store"})
