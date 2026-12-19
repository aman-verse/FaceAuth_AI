import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest


@pytest.fixture
def locker():
    path = Path(__file__).parents[1] / "lab" / "ubuntu" / "face.py"
    spec = importlib.util.spec_from_file_location("locker", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_scope(locker):
    env = dict(PAM_SERVICE="xfce4-screensaver", PAM_TYPE="auth", PAM_USER="faceguest")
    assert locker.approved(env, "faceguest")
    assert not locker.approved(env, "root")
    for key, value in (
        ("PAM_SERVICE", "sudo"),
        ("PAM_SERVICE", "sshd"),
        ("PAM_TYPE", "account"),
        ("PAM_USER", "root"),
        ("PAM_RHOST", "remote"),
    ):
        assert not locker.approved({**env, key: value}, "faceguest")


def test_missing_profile_never_opens_camera(locker, monkeypatch):
    def missing(*_):
        raise FileNotFoundError

    monkeypatch.setattr(locker, "load_samples", missing)
    monkeypatch.setattr(locker.cv2, "VideoCapture", lambda *_: pytest.fail("Camera opened"))
    with pytest.raises(FileNotFoundError):
        locker.scan(False, None)


def test_late_match_is_rejected(locker, monkeypatch):
    # Read the fifth matching frame before the deadline, finish encoding after it.
    ticks = iter([0] + [1] * 9 + [8])
    monkeypatch.setattr(locker, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
    test_screen_scan(locker, monkeypatch, [1] * 5, False)


@pytest.mark.parametrize(
    "frames,expected",
    [
        ([1] * 5, True),
        ([1] * 4, False),
        ([1, 1, 0, 1, 1, 1], False),
        ([1, 1, 2, 1, 1, 1], False),
        ([2] * 6, False),
        ([], False),
    ],
)
def test_screen_scan(locker, monkeypatch, frames, expected):
    vectors = np.eye(128, dtype=np.float32)
    pending = iter(frames)
    closed = []
    camera = SimpleNamespace(
        isOpened=lambda: True,
        set=lambda *_: True,
        read=lambda: (False, None) if (frame := next(pending, None)) is None else (True, frame),
        release=lambda: closed.append(True),
    )
    monkeypatch.setattr(locker.cv2, "VideoCapture", lambda *_: camera)
    monkeypatch.setattr(locker.cv2, "setNumThreads", lambda *_: None)
    monkeypatch.setattr(locker, "load_samples", lambda _, n: np.tile(vectors[1], (n, 1)))
    monkeypatch.setattr(locker, "FaceDetector", lambda _: SimpleNamespace(detect=lambda x: [x]))
    monkeypatch.setattr(
        locker, "FaceEncoder", lambda: SimpleNamespace(encode=lambda x, _: vectors[x])
    )
    monkeypatch.setattr(locker, "rejection_reason", lambda x, _: x == 0)
    assert locker.scan(False, None) is expected
    assert closed == [True]
