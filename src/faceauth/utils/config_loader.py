import json
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parents[3] / "config" / "settings.json"
if getattr(sys, "frozen", False):
    from faceauth.database.connection import database_path

    template = Path(sys._MEIPASS) / "config" / "settings.json"
    DEFAULT_CONFIG = database_path().with_name("settings.json")
    if not DEFAULT_CONFIG.exists():
        DEFAULT_CONFIG.write_bytes(template.read_bytes())


def load_confidence(path: Path = DEFAULT_CONFIG) -> float:
    try:
        score = json.loads(path.read_text(encoding="utf-8-sig"))["detection"]["confidence"]
    except (KeyError, TypeError) as exc:
        raise ValueError("Missing detection.confidence in settings.json") from exc
    if type(score) not in (float, int) or not 0 < score <= 1:
        raise ValueError("Detection confidence must be above 0 and at most 1.")
    return float(score)


@dataclass(frozen=True)
class AuthSettings:
    timeout_seconds: int
    max_failed_attempts: int
    cooldown_seconds: int
    log_retention_days: int
    liveness_timeout_seconds: int = 15

    def __post_init__(self) -> None:
        for field, value in vars(self).items():
            if type(value) is not int or not 1 <= value <= 86400:
                raise ValueError(f"{field} must be an integer between 1 and 86400.")
        if self.liveness_timeout_seconds > self.timeout_seconds:
            raise ValueError("Liveness timeout cannot exceed the authentication timeout.")


def load_auth(path: Path = DEFAULT_CONFIG) -> AuthSettings:
    try:
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
        return AuthSettings(
            **obj["authentication"],
            **obj["privacy"],
            liveness_timeout_seconds=obj["liveness"]["timeout_seconds"],
        )
    except (TypeError, KeyError, ValueError, OSError) as exc:
        raise ValueError(f"Check {path}. {exc}") from exc


@dataclass(frozen=True)
class RecognitionSettings:
    similarity_threshold: float
    required_consecutive_frames: int
    sample_count: int

    def __post_init__(self) -> None:
        threshold = self.similarity_threshold
        if type(threshold) not in (int, float) or not 0 < threshold <= 1:
            raise ValueError("Cosine threshold must be above 0 and at most 1.")
        frames = self.required_consecutive_frames
        if type(frames) is not int or frames < 2:
            raise ValueError("At least two consecutive frames are required.")
        if type(self.sample_count) is not int or not 15 <= self.sample_count <= 30:
            raise ValueError("Choose 15 to 30 enrollment samples.")


def load_recognition(path: Path = DEFAULT_CONFIG) -> RecognitionSettings:
    try:
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
        return RecognitionSettings(**obj["recognition"], **obj["enrollment"])
    except (TypeError, KeyError, ValueError, OSError) as exc:
        raise ValueError(f"Check {path}. {exc}") from exc


@dataclass(frozen=True)
class CameraSettings:
    index: int
    width: int
    height: int
    fps: int

    def __post_init__(self) -> None:
        for name, value in vars(self).items():
            minimum = 0 if name == "index" else 1
            if type(value) is not int or not minimum <= value <= 2**31 - 1:
                raise ValueError(f"Invalid camera {name}. Expected an integer >= {minimum}.")


def load_settings(path: Path = DEFAULT_CONFIG) -> CameraSettings:
    try:
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
        return CameraSettings(**obj["camera"])
    except (TypeError, KeyError, ValueError, OSError) as exc:
        raise ValueError(f"Check {path}. {exc}") from exc
