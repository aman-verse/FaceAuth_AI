"""One VM-only reference, protected under the current Windows account."""

import os
import tempfile
from pathlib import Path

import numpy as np

from faceauth.database.windows_protection import dpapi
from faceauth.recognition.model import SHA256

HEADER = b"FaceAuth-lab-v1\0" + bytes.fromhex(SHA256)
SHAPE = (15, 128)


def validate(samples):
    if samples.shape != SHAPE or not np.allclose(np.linalg.norm(samples, axis=1), 1, atol=1e-4):
        raise ValueError("Invalid face reference")


def save(path: Path, samples):
    validate(samples)
    data = HEADER + samples.astype("<f4", copy=False).tobytes()
    sealed = dpapi(data, decrypt=False)
    if dpapi(sealed, decrypt=True) != data:
        raise ValueError("Profile protection failed")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(sealed)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            # Windows rename fails if another enrollment has won the race.
            if path.exists():
                raise FileExistsError(path)
            temp.rename(path)
        finally:
            f.close()
            temp.unlink(missing_ok=True)


def load(path: Path):
    with path.open("rb") as f:
        raw = dpapi(f.read(65537), decrypt=True)
    if not raw.startswith(HEADER):
        raise ValueError("Incompatible profile")
    samples = np.frombuffer(raw, dtype="<f4", offset=len(HEADER)).reshape(SHAPE).copy()
    validate(samples)
    return samples
