"""Where people's heads, eyes, shoulders and hands are, so styles can place doodles around them.

With MediaPipe installed (`pip install mediapipe`, optional), face and pose landmarks are used:
head, tilt, eye outlines, shoulders and hands. Without it, the head is guessed from the person
mask (no eyes, hands or tilt), so every style still works.
"""
from __future__ import annotations

import importlib.util
from dataclasses import dataclass, field, replace

import cv2
import numpy as np

# MediaPipe face mesh points (478-point model).
FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148,
             176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
EYE_A = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]   # the person's right eye
EYE_B = [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]  # the person's left eye
FOREHEAD, CHIN = 10, 152


@dataclass
class Person:
    head: np.ndarray            # head centre (x, y) in frame pixels, hair included
    radius: float               # about half the head height
    angle: float = 0.0          # head tilt in radians (0 = upright)
    eyes: tuple[np.ndarray, np.ndarray] | None = None  # outlines of the two eyes, left one (in the image) first
    face: np.ndarray | None = None                       # face outline (no hair)
    shoulders: tuple[np.ndarray, np.ndarray] | None = None  # left and right as seen in the image
    hands: list[np.ndarray] = field(default_factory=list)
    landmarks: bool = False     # True when found with MediaPipe, False when guessed from the mask

    def box(self) -> np.ndarray:
        """Head box (x0, y0, x1, y1)."""
        cx, cy = self.head
        return np.array([cx - 0.85 * self.radius, cy - self.radius, cx + 0.85 * self.radius, cy + self.radius])

    def moved(self, view) -> Person:
        """Where this person is in a frame of the 3D photo clip (the person moves as one piece)."""
        if view is None:
            return self
        d = view.focal

        def mv(p):
            return None if p is None else np.array([view.project(q, d) for q in np.atleast_2d(p)]).reshape(np.shape(p))

        return replace(self, head=mv(self.head), radius=self.radius * view.scale(d),
                       eyes=None if self.eyes is None else (mv(self.eyes[0]), mv(self.eyes[1])),
                       face=mv(self.face),
                       shoulders=None if self.shoulders is None else (mv(self.shoulders[0]), mv(self.shoulders[1])),
                       hands=[mv(h) for h in self.hands])


def mediapipe_available() -> bool:
    return importlib.util.find_spec("mediapipe") is not None


def guess_from_mask(mask: np.ndarray, frame_wh: tuple[int, int]) -> Person | None:
    """Guess the biggest person's head (and shoulders) from the shape of the person mask."""
    w, h = frame_wh
    m = mask.astype(np.float32)
    m = (m > (127 if m.max() > 1.5 else 0.5)).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    if n < 2:
        return None
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    if stats[k, cv2.CC_STAT_AREA] < 0.002 * m.size:
        return None
    x, y, bw, bh = stats[k, :4]
    comp = lab[y:y + bh, x:x + bw] == k
    widths = comp.sum(1).astype(np.float32)
    # Head width: look at a band from the top as tall as a head, refined a few times.
    est = float(widths[: max(2, int(0.1 * bh))].max())
    for _ in range(3):
        band = max(3, min(bh, int(1.25 * est)))
        est = max(3.0, float(np.percentile(widths[:band], 45)))
    band = max(3, min(bh, int(1.25 * est)))
    ys, xs = np.nonzero(comp[:band])
    sc = w / m.shape[1]
    radius = 0.6 * est
    cx = x + (xs.mean() if len(xs) else bw / 2)
    cy = y + radius
    shoulders = None
    below = np.flatnonzero(widths[int(min(bh - 1, 2 * radius)):] > 2.0 * est)
    if len(below):
        r = int(min(bh - 1, 2 * radius)) + int(below[0])
        cols = np.flatnonzero(comp[r])
        shoulders = (np.array([x + cols[0], y + r], np.float32) * sc, np.array([x + cols[-1], y + r], np.float32) * sc)
    radius = float(np.clip(radius * sc, 0.03 * max(w, h), 0.45 * max(w, h)))
    return Person(np.array([cx, cy], np.float32) * sc, radius, shoulders=shoulders)


class PeopleFinder:
    """Finds people in a frame. Uses MediaPipe when it is installed and starts; otherwise the mask."""

    def __init__(self, log=print, landmarks: bool = True):
        self.face = self.pose = None
        if landmarks and mediapipe_available():
            try:
                self._start()
            except Exception as e:  # noqa: BLE001  (any MediaPipe problem: fall back to the mask)
                log(f"Face landmarks are not available ({e}). Doodles are placed from the person mask instead.")
                self.face = self.pose = None

    def _start(self) -> None:
        from mediapipe.tasks.python import BaseOptions, vision

        from .models import model_path

        mode = vision.RunningMode.IMAGE
        self.face = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model_path("face_landmarks"))),
            running_mode=mode, num_faces=4))
        self.pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model_path("pose_landmarks"))),
            running_mode=mode, num_poses=4))

    @property
    def has_landmarks(self) -> bool:
        return self.face is not None

    def find(self, img: np.ndarray, mask: np.ndarray | None) -> list[Person]:
        """People in the image, biggest head first."""
        h, w = img.shape[:2]
        people = self._landmarks(img) if self.face is not None else []
        if not people and mask is not None:
            guess = guess_from_mask(mask, (w, h))
            people = [guess] if guess else []
        return sorted(people, key=lambda p: -p.radius)

    def _landmarks(self, img: np.ndarray) -> list[Person]:
        import mediapipe as mp

        h, w = img.shape[:2]
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(img[:, :, ::-1]))
        faces = self.face.detect(image).face_landmarks
        poses = self.pose.detect(image).pose_landmarks if self.pose is not None else []
        bodies = [np.array([[p.x * w, p.y * h, getattr(p, "visibility", 1.0) or 0.0] for p in pose]) for pose in poses]
        people = []
        for lm in faces:
            pts = np.array([[p.x * w, p.y * h] for p in lm], np.float32)
            oval = pts[FACE_OVAL]
            top, chin = pts[FOREHEAD], pts[CHIN]
            face_h = float(np.linalg.norm(chin - top))
            up = (top - chin) / max(face_h, 1e-6)
            eye_a, eye_b = pts[EYE_A], pts[EYE_B]
            left, right = (eye_a, eye_b) if eye_a[:, 0].mean() < eye_b[:, 0].mean() else (eye_b, eye_a)
            d = right.mean(0) - left.mean(0)
            person = Person(head=oval.mean(0) + up * 0.12 * face_h, radius=0.66 * face_h,
                            angle=float(np.arctan2(d[1], d[0])), eyes=(left, right), face=oval, landmarks=True)
            if bodies:  # the body whose nose is closest to this face
                nose = pts[1]
                body = min(bodies, key=lambda b: float(np.linalg.norm(b[0, :2] - nose)))
                if np.linalg.norm(body[0, :2] - nose) < face_h:
                    sh = sorted([body[11], body[12]], key=lambda q: q[0])
                    if min(sh[0][2], sh[1][2]) > 0.5:
                        person.shoulders = (sh[0][:2].astype(np.float32), sh[1][:2].astype(np.float32))
                    person.hands = [body[k][:2].astype(np.float32) for k in (15, 16) if body[k][2] > 0.5]
            people.append(person)
        return people

    def close(self) -> None:
        for t in (self.face, self.pose):
            if t is not None:
                t.close()
        self.face = self.pose = None
