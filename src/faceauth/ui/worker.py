"""The capture thread owns its camera, model instances and SQLite connection."""

import sqlite3
from contextlib import closing
from pathlib import Path
from time import monotonic

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from faceauth.authentication.auth_service import authenticate
from faceauth.camera.camera_manager import CameraError, CameraManager
from faceauth.database.connection import connect
from faceauth.database.repository import Repository
from faceauth.detection.face_detector import FaceDetector
from faceauth.recognition.face_encoder import FaceEncoder
from faceauth.recognition.session import Session
from faceauth.services.enrollment_service import Enrollment
from faceauth.utils.config_loader import load_confidence, load_recognition, load_settings


class CaptureWorker(QThread):
    frame = Signal(QImage, str, int)

    def __init__(
        self, path: Path, repo: Repository, register: bool, *, face_only: bool = False
    ):
        super().__init__()
        self.path = path
        self.cipher = repo.cipher
        self.settings = repo.settings
        self.register = register
        self.face_only = face_only and not register
        self.pending: Enrollment | None = None
        self.success = False
        self.message = "Scan canceled."
        self.camera_state = ""

    def run(self) -> None:
        try:
            encoder = FaceEncoder()
            if self.register:
                settings = load_recognition()
                pending = Enrollment(settings)
                session = Session(encoder, {}, settings, pending)
                if self.preview(session, seconds=90):
                    self.pending = pending
                    self.message = "Samples ready. Save this profile or discard it."
                elif session.timed_out:
                    self.message = "Capture timed out after 90 seconds. Samples discarded."
            else:
                with closing(connect(self.path)) as db:
                    repo = Repository(db, self.cipher, self.settings)
                    self.success, self.message = authenticate(
                        repo, encoder, self.preview, face_only=self.face_only
                    )
        except (ValueError, CameraError, OSError, sqlite3.Error) as exc:
            self.message = str(exc)
        except cv2.error:
            self.message = "Image processing failed. Check your camera and model files."

    def preview(self, session: Session, seconds: int | None = None) -> bool:
        detector = FaceDetector(load_confidence())
        if self.isInterruptionRequested():
            return False
        try:
            with CameraManager(load_settings()) as camera:
                started = monotonic()
                last_frame = 0.0
                while not self.isInterruptionRequested():
                    pixels = camera.read()
                    self.camera_state = "Available at last scan"
                    status = session.process(pixels, detector.detect(pixels))
                    now = monotonic()
                    if self.isInterruptionRequested():
                        return False
                    if seconds and now - started >= seconds:
                        session.timed_out = True
                        return False
                    if now - last_frame >= 1 / 30:
                        h, w = pixels.shape[:2]
                        image = QImage(
                            pixels.data, w, h, pixels.strides[0], QImage.Format.Format_BGR888
                        ).copy()
                        count = len(session.enrollment.samples) if session.enrollment else 0
                        self.frame.emit(image, status, count)
                        last_frame = now
                    if session.enrollment and session.enrollment.complete:
                        return True
                    if self.face_only and session.result.name:
                        return True
                    if session.liveness:
                        if session.liveness.status in ("timeout", "failed"):
                            return False
                        if session.liveness.status == "passed":
                            return True
        except CameraError:
            self.camera_state = "Unavailable at last scan"
            raise
        return False
