import logging
import sys
from collections.abc import Callable
from threading import Lock
from types import TracebackType
from typing import Self

import cv2
import numpy as np

from faceauth.utils.config_loader import CameraSettings

_session = Lock()


class CameraError(RuntimeError):
    """A camera session cannot start or continue."""


def backends() -> tuple[int, ...]:
    if sys.platform == "win32":
        return cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY
    if sys.platform.startswith("linux"):
        return cv2.CAP_V4L2, cv2.CAP_ANY
    return (cv2.CAP_ANY,)


class CameraManager:
    """One active capture per application process."""

    def __init__(
        self,
        settings: CameraSettings,
        factory: Callable[[int, int], cv2.VideoCapture] = cv2.VideoCapture,
    ):
        self.settings = settings
        self.factory = factory
        self._capture: cv2.VideoCapture | None = None
        self._first: np.ndarray | None = None

    def open(self) -> None:
        if not _session.acquire(blocking=False):
            raise CameraError("A camera session is already active.")
        cfg = self.settings
        try:
            for backend in backends():
                candidate = None
                try:
                    candidate = self.factory(cfg.index, backend)
                    if not candidate.isOpened():
                        continue
                    for prop, value in (
                        (cv2.CAP_PROP_FRAME_WIDTH, cfg.width),
                        (cv2.CAP_PROP_FRAME_HEIGHT, cfg.height),
                        (cv2.CAP_PROP_FPS, cfg.fps),
                    ):
                        if not candidate.set(prop, value):
                            logging.warning("Driver declined camera property %d", prop)
                    # Some drivers open successfully but never deliver a frame.
                    self._first = self._read_frame(candidate)
                    self._capture = candidate
                    return
                except (cv2.error, OSError, CameraError):
                    logging.warning("Camera backend %d unavailable", backend)
                finally:
                    if candidate is not None and self._capture is None:
                        candidate.release()
            raise CameraError(
                f"Cannot read camera {cfg.index}. Check permissions, camera index, "
                "privacy shutter and applications using the camera."
            )
        finally:
            if self._capture is None:
                _session.release()

    @staticmethod
    def _read_frame(capture: cv2.VideoCapture) -> np.ndarray:
        try:
            ok, frame = capture.read()
        except (cv2.error, OSError) as exc:
            raise CameraError("Camera read failed. Check the connection.") from exc
        if not ok or frame is None or not frame.size:
            raise CameraError("Camera stopped sending frames. Reconnect and retry.")
        return frame

    def read(self) -> np.ndarray:
        if self._capture is None:
            raise CameraError("Open the camera first.")
        if self._first is not None:
            frame, self._first = self._first, None
            return frame
        try:
            return self._read_frame(self._capture)
        except CameraError:
            self.close()
            raise

    def close(self) -> None:
        if self._capture is not None:
            capture, self._capture = self._capture, None
            self._first = None
            try:
                capture.release()
            finally:
                _session.release()

    def __enter__(self) -> Self:
        self.open()
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.close()
