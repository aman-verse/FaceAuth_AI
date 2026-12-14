"""Basic RGB head-turn challenge. A passing gesture does not establish physical presence."""

import math
import secrets
from time import monotonic

from faceauth.detection.face_detector import Face


def nose_offset(face: Face) -> float | None:
    """Project nose displacement onto the eye line in units of eye separation."""
    if len(face.landmarks) != 5:
        return None
    left, right = sorted(face.landmarks[:2])
    nx, ny = face.landmarks[2]
    dx, dy = right[0] - left[0], right[1] - left[1]
    if dx < 10 or abs(dy) > dx:
        return None
    offset = ((nx - left[0]) * dx + (ny - left[1]) * dy) / (dx * dx + dy * dy) - 0.5
    return offset if math.isfinite(offset) and abs(offset) <= 0.85 else None


class LivenessDetector:
    """One challenge per attempt. Lost tracking clears progress without extending time."""

    def __init__(self, timeout: int, confirmation_frames: int):
        self.timeout = timeout
        self.confirmation_frames = confirmation_frames
        self.direction = secrets.choice(("LEFT", "RIGHT"))
        self.deadline: float | None = None
        self.identity: str | None = None
        self.stage = "center"
        self.count = 0
        self.baseline = 0.0

    @property
    def status(self) -> str:
        if self.deadline is None:
            return "not_checked"
        if self.stage in ("passed", "timeout", "failed"):
            return self.stage
        return "incomplete"

    def update(self, name: str | None, face: Face | None, fallback: str) -> str:
        if self.stage in ("passed", "timeout", "failed"):
            return self.stage
        now = monotonic()
        if self.deadline is not None and now >= self.deadline:
            self.stage = "timeout"
            return "Head turn timed out"
        if name and self.identity and name != self.identity:
            self.stage = "failed"
            return "Identity changed"
        offset = nose_offset(face) if name and face else None
        if offset is None:
            self.stage = "center"
            self.count = 0
            self.baseline = 0.0
            return fallback if not name else "Face the camera directly"
        if self.deadline is None:
            self.deadline = now + self.timeout
            self.identity = name

        if self.stage == "center":
            if abs(offset) <= 0.10:
                self.count += 1
                self.baseline += (offset - self.baseline) / self.count
            else:
                self.count = 0
                self.baseline = 0.0
            if self.count >= 3:
                self.stage, self.count = "turn", 0
        elif self.stage == "turn":
            # A person's left is image-right in an unmirrored camera frame.
            sign = 1 if self.direction == "LEFT" else -1
            turned = sign * (offset - self.baseline) >= 0.17 and sign * offset >= 0.12
            self.count = self.count + 1 if turned else 0
            if self.count >= 3:
                self.stage, self.count = "return", 0
        else:
            centered = abs(offset - self.baseline) <= 0.08 and abs(offset) <= 0.10
            self.count = self.count + 1 if centered else 0
            if self.count >= self.confirmation_frames:
                self.stage = "passed"
                return "Head turn complete"

        prompt = {
            "center": "Look straight at the camera",
            "turn": f"Turn your head to YOUR {self.direction} and hold",
            "return": "Look straight again and hold",
        }[self.stage]
        return f"{prompt}   {math.ceil(self.deadline - now)}s"
