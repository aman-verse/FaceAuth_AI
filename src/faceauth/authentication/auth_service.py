from collections.abc import Callable

import cv2

from faceauth.camera.camera_manager import CameraError
from faceauth.database.repository import Repository
from faceauth.liveness.liveness_detector import LivenessDetector
from faceauth.recognition.face_encoder import FaceEncoder
from faceauth.recognition.session import Session
from faceauth.utils.config_loader import load_recognition


def authenticate(
    repo: Repository,
    encoder: FaceEncoder,
    preview: Callable[..., bool],
    seconds: int | None = None,
    *,
    face_only: bool = False,
) -> tuple[bool, str]:
    """Require a stable identity and, by default, a completed gesture."""
    wait = repo.cooldown()
    if wait:
        return False, f"Cooldown. Try again in {wait} seconds."
    users = {row["username"]: row["user_id"] for row in repo.users() if row["is_active"]}
    if not users:
        return False, "No active profiles. Enroll or enable one first."
    settings = load_recognition()
    challenge = (
        None
        if face_only
        else LivenessDetector(
            repo.settings.liveness_timeout_seconds, settings.required_consecutive_frames
        )
    )
    session = Session(encoder, repo.profiles(), settings, liveness=challenge)
    timeout = repo.settings.timeout_seconds
    uid = None
    try:
        finished = preview(seconds=min(seconds or timeout, timeout), session=session)
        match = session.result
        if challenge and challenge.status == "timeout":
            reason = "Head turn timed out"
        elif challenge and challenge.status == "failed":
            reason = "Identity changed during challenge"
        elif session.timed_out:
            reason = f"Timeout. {session.issue}"
        elif not finished:
            reason = "Canceled"
        elif not match.name or session.matcher.streak < settings.required_consecutive_frames:
            reason = session.issue
        elif challenge and (challenge.status != "passed" or challenge.identity != match.name):
            reason = "Head turn incomplete"
        else:
            uid = users.get(match.name)
            reason = None if uid else "Profile changed"
    except (CameraError, OSError, cv2.error, ValueError):
        reason = "Camera or processing error"
    except KeyboardInterrupt:
        reason = "Canceled"
    success = repo.record(
        uid,
        reason,
        session.result.score,
        liveness=challenge.status if challenge else "face_only",
        face_only=face_only,
    )
    if success:
        method = "Face only" if face_only else "Head turn passed"
        return True, f"Demo unlocked for {session.result.name} ({method})"
    return False, reason or "Profile unavailable or cooldown active"
