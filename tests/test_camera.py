from unittest.mock import Mock

import cv2
import numpy as np
import pytest

from faceauth.camera import camera_manager as module
from faceauth.camera.camera_manager import CameraError, CameraManager
from faceauth.utils.config_loader import CameraSettings, load_settings

CFG = CameraSettings(2, 640, 480, 30)
FRAME = np.zeros((8, 8, 3), dtype=np.uint8)


def device():
    capture = Mock()
    capture.isOpened.return_value = True
    capture.read.return_value = True, FRAME
    return capture


def test_fallback_and_release(monkeypatch):
    monkeypatch.setattr(module, "backends", lambda: (1, 2, 3))
    unavailable, empty, ready = device(), device(), device()
    unavailable.isOpened.return_value = False
    empty.read.return_value = False, None
    factory = Mock(side_effect=[unavailable, empty, ready])
    with CameraManager(CFG, factory) as camera:
        assert camera.read() is FRAME
        assert camera.read() is FRAME
        factory.assert_called_with(2, 3)
        ready.set.assert_any_call(cv2.CAP_PROP_FPS, 30)
        ready.set.assert_any_call(cv2.CAP_PROP_FRAME_WIDTH, 640)
    for capture in (unavailable, empty, ready):
        capture.release.assert_called_once()


def test_denied_then_reopen():
    with pytest.raises(CameraError, match="permissions"):
        CameraManager(CFG, Mock(side_effect=PermissionError)).open()
    with CameraManager(CFG, Mock(return_value=device())):
        with pytest.raises(CameraError, match="already"):
            CameraManager(CFG, Mock()).open()


def test_disconnect():
    capture = device()
    with CameraManager(CFG, Mock(return_value=capture)) as camera:
        camera.read()
        capture.read.side_effect = OSError
        with pytest.raises(CameraError, match="connection"):
            camera.read()
    capture.release.assert_called_once()
    with pytest.raises(CameraError, match="first"):
        camera.read()


@pytest.mark.parametrize("bad", ["{}", "{", '{"camera":null}', "[]"])
def test_bad_config(bad):
    path = Mock()
    path.read_text.return_value = bad
    with pytest.raises(ValueError):
        load_settings(path)


@pytest.mark.parametrize("index,fps", [(-1, 30), (True, 30), (0, 0), (0, "30")])
def test_invalid_values(index, fps):
    with pytest.raises(ValueError):
        CameraSettings(index, 640, 480, fps)


def test_settings():
    assert isinstance(load_settings(), CameraSettings)
