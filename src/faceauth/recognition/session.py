from time import perf_counter

import numpy as np

from faceauth.detection.face_detector import Face, draw_faces, rejection_reason
from faceauth.liveness.liveness_detector import LivenessDetector
from faceauth.recognition.face_encoder import FaceEncoder
from faceauth.recognition.face_matcher import Match, Profiles, Recognition
from faceauth.services.enrollment_service import Enrollment
from faceauth.utils.config_loader import RecognitionSettings


class Session:
    """Process unannotated frames for one enrollment or recognition preview."""

    def __init__(
        self,
        encoder: FaceEncoder,
        profiles: Profiles,
        settings: RecognitionSettings,
        enrollment: Enrollment | None = None,
        *,
        liveness: LivenessDetector | None = None,
    ):
        self.encoder = encoder
        self.matcher = Recognition(profiles, settings)
        self.enrollment = enrollment
        self.settings = settings
        self.liveness = liveness
        self.timed_out = False
        self.result = Match(None, None)
        self.issue = "No usable frame"

    def process(self, frame: np.ndarray, faces: list[Face]) -> str:
        """Extract features before drawing any preview graphics."""
        reason = rejection_reason(frame, faces)
        status = self._update(frame, faces, reason)
        if self.liveness:
            face = faces[0] if not reason else None
            status = self.liveness.update(self.result.name, face, status)
            if self.liveness.status == "incomplete":
                self.issue = "Head turn incomplete"
        draw_faces(frame, faces, reason is None)
        return status

    def _update(self, frame: np.ndarray, faces: list[Face], reason: str | None) -> str:
        if reason:
            self.matcher.reset()
            self.result = Match(None, None)
            self.issue = reason
        if self.enrollment:
            if not reason:
                vector = self.encoder.encode(frame, faces[0])
                reason = self.enrollment.add(vector, perf_counter())
            count = len(self.enrollment.samples)
            return f"Enroll {count}/{self.settings.sample_count}   {reason}"
        if reason:
            return reason
        result = self.matcher.update(self.encoder.encode(frame, faces[0]))
        self.result = result
        self.issue = "Inconsistent match" if self.matcher.streak else "Unknown face"
        if self.matcher.streak and not result.name:
            label = (
                f"Checking {self.matcher.streak}/{self.settings.required_consecutive_frames}"
            )
        else:
            label = result.name or "Unknown"
        return f"{label}   cosine {result.score:.3f}" if result.score is not None else label
