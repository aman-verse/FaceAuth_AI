from dataclasses import dataclass

import cv2
import numpy as np

from faceauth.detection.model import MODEL, verify


@dataclass(frozen=True)
class Face:
    box: tuple[int, int, int, int]
    landmarks: tuple[tuple[float, float], ...]
    confidence: float


class FaceDetector:
    def __init__(self, confidence: float):
        if not MODEL.is_file():
            raise ValueError("YuNet is missing. Run scripts/download_models.py first.")
        verify(MODEL.read_bytes())
        self.engine = cv2.FaceDetectorYN.create(str(MODEL), "", (320, 320), confidence)

    def detect(self, frame: np.ndarray) -> list[Face]:
        height, width = frame.shape[:2]
        self.engine.setInputSize((width, height))
        _, rows = self.engine.detect(frame)
        if rows is None:
            return []
        return [
            Face(
                tuple(round(float(v)) for v in row[:4]),
                tuple((float(x), float(y)) for x, y in row[4:14].reshape(5, 2)),
                float(row[14]),
            )
            for row in rows
        ]


def rejection_reason(frame: np.ndarray, faces: list[Face]) -> str | None:
    """Return None only for a single usable face. Never infer identity."""
    if not faces:
        return "No face detected"
    if len(faces) != 1:
        return "Only one person in view, please"
    x, y, w, h = faces[0].box
    if min(w, h) < 90:
        return "Move closer"
    if x < 0 or y < 0 or x + w > frame.shape[1] or y + h > frame.shape[0]:
        return "Center your face"
    gray = cv2.cvtColor(frame[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY)
    if not 50 <= gray.mean() <= 210:
        return "Adjust lighting"
    if cv2.Laplacian(gray, cv2.CV_64F).var() < 60:
        return "Hold still and check focus"
    return None


def annotate(frame: np.ndarray, faces: list[Face]) -> str:
    reason = rejection_reason(frame, faces)
    draw_faces(frame, faces, reason is None)
    return reason or "Face quality OK"


def draw_faces(frame: np.ndarray, faces: list[Face], usable: bool) -> None:
    color = (104, 221, 82) if usable else (40, 180, 255)
    for face in faces:
        x, y, w, h = face.box
        cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
        for px, py in face.landmarks:
            cv2.circle(frame, (round(px), round(py)), 2, color, -1)
        cv2.putText(
            frame,
            f"{face.confidence:.1%}",
            (max(0, x), max(58, y - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            color,
            2,
        )
