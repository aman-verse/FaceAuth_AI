from unittest.mock import MagicMock, Mock

import numpy as np

import main


def test_preview_quit(monkeypatch):
    camera = MagicMock()
    camera.__enter__.return_value.read.return_value = np.zeros((480, 640, 3), dtype=np.uint8)
    monkeypatch.setattr(main, "CameraManager", Mock(return_value=camera))
    display = Mock()
    display.waitKey.return_value = ord("q")
    monkeypatch.setattr(main, "cv2", display)
    main.preview()
    display.imshow.assert_called_once()
    display.destroyAllWindows.assert_called_once()
    camera.__exit__.assert_called_once()


def test_default_launch_keeps_camera_off(monkeypatch):
    monkeypatch.setattr(main.sys, "argv", ["main.py"])
    preview = Mock()
    monkeypatch.setattr(main, "preview", preview)
    assert main.main() == 0
    preview.assert_not_called()
