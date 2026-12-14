import cv2
import numpy as np

from faceauth.detection.face_detector import Face
from faceauth.recognition.model import MODEL, verify


def normalize(vector: np.ndarray) -> np.ndarray:
    """Return one finite, unit-length SFace vector."""
    vector = np.asarray(vector, dtype=np.float32)
    if vector.shape not in ((1, 128), (128,)):
        raise ValueError("Expected one 128-dimensional SFace embedding.")
    length = np.linalg.norm(vector)
    if not np.isfinite(length) or length <= 1e-8:
        raise ValueError("Invalid SFace embedding.")
    return vector.reshape(128) / length


class FaceEncoder:
    def __init__(self) -> None:
        if not MODEL.is_file():
            raise ValueError("SFace is missing. Run scripts/download_models.py first.")
        verify(MODEL.read_bytes())
        self.engine = cv2.FaceRecognizerSF.create(str(MODEL), "")

    def encode(self, frame: np.ndarray, face: Face) -> np.ndarray:
        """Use the five YuNet landmarks to align the original BGR pixels."""
        points = np.asarray(face.landmarks, dtype=np.float32)
        if points.shape != (5, 2) or not np.isfinite(points).all():
            raise ValueError("Expected five valid YuNet landmarks.")
        row = np.array([*face.box, *points.ravel(), face.confidence], dtype=np.float32)
        aligned = self.engine.alignCrop(frame, row)
        return normalize(self.engine.feature(aligned))
