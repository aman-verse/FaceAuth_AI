"""Local, single-user Xfce screen-lock experiment for the disposable Ubuntu VM."""

import os
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

from faceauth.detection.face_detector import FaceDetector, rejection_reason
from faceauth.recognition.face_encoder import FaceEncoder
from faceauth.recognition.face_matcher import Recognition
from faceauth.utils.config_loader import load_confidence, load_recognition

ACCOUNT = "faceguest"


def approved(env, user):
    return (
        user == ACCOUNT
        and env.get("PAM_SERVICE") == "xfce4-screensaver"
        and env.get("PAM_TYPE") == "auth"
        and env.get("PAM_USER") == ACCOUNT
        and not env.get("PAM_RHOST")
    )


def load_samples(path, count):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        info = os.fstat(f.fileno())
        if info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_size > 32768:
            raise ValueError("Unsafe profile")
        samples = np.load(f, allow_pickle=False)
    if (
        samples.shape != (count, 128)
        or samples.dtype != np.float32
        or not np.allclose(np.linalg.norm(samples, axis=1), 1, atol=1e-5)
    ):
        raise ValueError("Invalid profile")
    return samples


def scan(enroll, path):
    cfg = load_recognition()
    if not enroll:
        matcher = Recognition({ACCOUNT: load_samples(path, cfg.sample_count)}, cfg)
    cv2.setNumThreads(2)
    detector = FaceDetector(load_confidence())
    encoder = FaceEncoder()
    camera = cv2.VideoCapture(0, cv2.CAP_V4L2)
    try:
        if not camera.isOpened():
            return False
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        deadline = time.monotonic() + (35 if enroll else 7)
        samples = []
        while time.monotonic() < deadline:
            ok, frame = camera.read()
            if not ok:
                return False
            faces = detector.detect(frame)
            reason = rejection_reason(frame, faces)
            if reason:
                if enroll:
                    print(reason, flush=True)
                    samples.clear()
                else:
                    matcher.reset()
                continue
            vector = encoder.encode(frame, faces[0])
            if time.monotonic() >= deadline:
                return False
            if not enroll:
                if matcher.update(vector).name == ACCOUNT:
                    return True
                continue
            if samples and float(samples[0] @ vector) < cfg.similarity_threshold:
                samples.clear()
                continue
            samples.append(vector)
            print(f"Registration {len(samples)}/{cfg.sample_count}", flush=True)
            if len(samples) == cfg.sample_count:
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
                    np.save(f, np.stack(samples), allow_pickle=False)
                os.replace(f.name, path)
                return True
        return False
    finally:
        camera.release()


def main():
    import pwd

    user = pwd.getpwuid(os.getuid())
    if user.pw_name != ACCOUNT or os.geteuid() != os.getuid():
        return 1
    profile = Path(user.pw_dir) / ".faceauth-lab" / "profile.npy"
    if sys.argv[1:] == ["enroll"] and sys.stdin.isatty():
        print("Only enroll yourself. RGB cameras can accept a photo. Test VM only.")
        if input("Save a local face template? Type YES to continue: ") != "YES":
            return 1
        ok = scan(True, profile)
        print("Enrollment complete" if ok else "Enrollment failed")
        return 0 if ok else 1
    if sys.argv[1:] == ["verify"] and approved(os.environ, user.pw_name):
        return 0 if scan(False, profile) else 1
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(1)
