"""Optional, per-user Windows copy of a single profile for the lid watcher."""

import os
import tempfile
from pathlib import Path

import numpy as np

from faceauth.database.windows_protection import dpapi
from faceauth.recognition.model import SHA256

HEADER = b"FaceAuth-Lid-v1\0" + bytes.fromhex(SHA256)


def validate(samples):
    if (
        samples.ndim != 2
        or samples.shape[1] != 128
        or not 15 <= len(samples) <= 30
        or not np.allclose(np.linalg.norm(samples, axis=1), 1, atol=1e-4)
    ):
        raise ValueError("Invalid lid template.")


def save(path: Path, profiles, stamp):
    if len(profiles) != 1 or len(stamp) != 32:
        raise ValueError("Expected one active profile.")
    samples = next(iter(profiles.values()))
    validate(samples)
    data = HEADER + stamp + samples.astype("<f4", copy=False).tobytes()
    encrypted = dpapi(data, decrypt=False)
    if dpapi(encrypted, decrypt=True) != data:
        raise ValueError("Protection check failed.")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(encrypted)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            tmp.replace(path)
        finally:
            f.close()
            tmp.unlink(missing_ok=True)


def load(path: Path, stamp):
    with path.open("rb") as f:
        data = dpapi(f.read(65537), decrypt=True)
    prefix = HEADER + stamp
    if len(stamp) != 32 or not data.startswith(prefix):
        raise ValueError("Enrollment changed. Run ConfigureLid.cmd again.")
    samples = np.frombuffer(data, dtype="<f4", offset=len(prefix)).reshape(-1, 128).copy()
    validate(samples)
    return {"enrolled": samples}
