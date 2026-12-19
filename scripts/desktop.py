"""Windowed package entry point and camera-free diagnostic."""

import os
import sys
from contextlib import closing
from pathlib import Path


def self_test() -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    import numpy as np
    from PySide6.QtWidgets import QApplication

    from faceauth.database.connection import connect
    from faceauth.database.crypto import unlock
    from faceauth.database.repository import Repository
    from faceauth.detection.face_detector import Face, FaceDetector
    from faceauth.recognition.face_encoder import FaceEncoder
    from faceauth.ui.capture_page import ART
    from faceauth.ui.main_window import MainWindow
    from faceauth.utils.config_loader import load_auth, load_confidence

    app = QApplication([])
    frame = np.zeros((480, 640, 3), np.uint8)
    FaceDetector(load_confidence()).detect(frame)
    face = Face((10, 10, 130, 130), ((55, 60), (95, 60), (75, 85), (58, 105), (92, 105)), 0.99)
    vector = FaceEncoder().encode(frame, face)
    with closing(connect(":memory:")) as db:
        repo = Repository(db, unlock(db, os.urandom(32).hex()), load_auth())
        repo.register("Test", np.stack([vector] * 20))
        window = MainWindow(Path(":memory:"), db)
        window.open_workspace(repo)
        window.show()
        app.processEvents()
        if not ART.is_file() or not window.isVisible() or "Test" not in repo.profiles():
            raise RuntimeError("Package diagnostic failed.")
        window.close()


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        from faceauth.ui.main_window import run

        sys.exit(run())
