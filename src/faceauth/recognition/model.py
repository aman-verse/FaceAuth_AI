import hashlib
import sys
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3]))
MODEL = ROOT / "models" / "face_recognition_sface_2021dec.onnx"
URL = (
    "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/"
    "models/face_recognition_sface/" + MODEL.name
)
SIZE = 38696353
SHA256 = "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"


def verify(data: bytes) -> None:
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("SFace checksum mismatch. Run scripts/download_models.py again.")
