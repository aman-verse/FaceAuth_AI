import hashlib
import sys
from pathlib import Path

SIZE = 232589

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3]))
MODEL = ROOT / "models" / "face_detection_yunet_2023mar.onnx"
URL = (
    "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/"
    "models/face_detection_yunet/" + MODEL.name
)
SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"


def verify(data: bytes) -> None:
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("YuNet checksum mismatch. Run scripts/download_models.py again.")
