"""Model files: where they live, one-time download, and ONNX Runtime sessions."""
from __future__ import annotations

import os
import urllib.request
from pathlib import Path

MODELS_DIR = Path(os.environ.get("DOODLIFY_MODELS", Path(__file__).resolve().parent.parent / "models"))

MODELS = {
    # Person segmentation (U^2-Net human seg), about 175 MB.
    "person": (
        "u2net_human_seg.onnx",
        "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net_human_seg.onnx",
    ),
    # Monocular depth (Depth Anything V2 Small), about 100 MB.
    "depth": (
        "depth_anything_v2_small.onnx",
        "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx",
    ),
}

# Only used when MediaPipe is installed (optional): face and body landmarks for placing doodles.
OPTIONAL_MODELS = {
    "face_landmarks": (
        "face_landmarker.task",
        "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/"
        "face_landmarker.task",
    ),
    "pose_landmarks": (
        "pose_landmarker_lite.task",
        "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/"
        "pose_landmarker_lite.task",
    ),
}


def model_path(key: str, log=print) -> Path:
    """Return the local path of a model, downloading it the first time."""
    name, url = MODELS[key] if key in MODELS else OPTIONAL_MODELS[key]
    path = MODELS_DIR / name
    if path.exists() and path.stat().st_size > 1_000_000:
        return path
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    log(f"Downloading {name} (one time only, please wait)...")
    tmp = path.with_suffix(".part")
    req = urllib.request.Request(url, headers={"User-Agent": "doodlify"})
    with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        done, last = 0, -1
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if total:
                pct = done * 100 // total
                if pct // 10 != last:
                    last = pct // 10
                    log(f"  {pct}%")
    tmp.replace(path)
    return path


def providers(device: str = "auto") -> list[str]:
    import onnxruntime as ort

    available = ort.get_available_providers()
    if device in ("auto", "gpu") and "CUDAExecutionProvider" in available:
        return ["CUDAExecutionProvider", "CPUExecutionProvider"]
    if device == "gpu":
        print("GPU requested but not available (install onnxruntime-gpu). Using the CPU.")
    return ["CPUExecutionProvider"]


def session(key: str, device: str = "auto", log=print):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.log_severity_level = 3
    # Low-memory settings: roughly halve RAM use (matters on small servers) at the same speed.
    opts.enable_cpu_mem_arena = False
    opts.enable_mem_pattern = False
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    return ort.InferenceSession(str(model_path(key, log)), opts, providers=providers(device))


def ensure_all(log=print) -> None:
    for key in MODELS:
        model_path(key, log)
