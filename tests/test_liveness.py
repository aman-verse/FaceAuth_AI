from unittest.mock import Mock

import pytest

from faceauth.detection.face_detector import Face
from faceauth.liveness.liveness_detector import LivenessDetector, nose_offset
from faceauth.utils.config_loader import AuthSettings


def pose(x: int, shift: int = 0, scale: int = 1) -> Face:
    points = ((40, 40), (100, 40), (70 + x, 70), (50, 95), (90, 95))
    return Face(
        (0, 0, 140, 140), tuple((px * scale + shift, py * scale) for px, py in points), 0.97
    )


def feed(challenge, offset, count, name="Alex"):
    for _ in range(count):
        prompt = challenge.update(name, pose(offset), "Checking")
    return prompt


@pytest.mark.parametrize(("direction", "offset"), [("LEFT", 15), ("RIGHT", -15)])
def test_direction_and_hold(monkeypatch, direction, offset):
    monkeypatch.setattr(
        "faceauth.liveness.liveness_detector.secrets.choice", lambda _: direction
    )
    live = LivenessDetector(15, 5)
    assert direction in feed(live, 0, 3)
    feed(live, -offset, 8)
    feed(live, offset, 2)
    feed(live, 0, 8)
    assert live.stage == "turn"
    assert "straight again" in feed(live, offset, 3)
    feed(live, 0, 4)
    assert live.status == "incomplete"
    feed(live, 0, 1)
    assert live.status == "passed"


def test_tracking_loss_resets_progress_without_time_extension(monkeypatch):
    clock = Mock(return_value=2)
    monkeypatch.setattr("faceauth.liveness.liveness_detector.monotonic", clock)
    live = LivenessDetector(10, 5)
    feed(live, 0, 3)
    feed(live, 15 if live.direction == "LEFT" else -15, 3)
    assert live.stage == "return"
    clock.return_value = 9
    live.update(None, None, "Only one person")
    feed(live, 0, 6)
    assert live.stage == "turn"
    clock.return_value = 12
    feed(live, 0, 3)
    assert live.status == "timeout"


def test_identity_switch_and_fresh_attempt():
    first = LivenessDetector(15, 5)
    feed(first, 0, 3)
    first.update(None, None, "Checking")
    feed(first, 0, 1, "Chris")
    assert first.status == "failed"
    second = LivenessDetector(15, 5)
    assert second.status == "not_checked"
    assert second.identity is None
    assert second.deadline is None


def test_geometry():
    assert nose_offset(pose(15, shift=80, scale=2)) == pytest.approx(0.25)
    assert nose_offset(pose(0, shift=52)) == pytest.approx(0)
    assert nose_offset(Face((0, 0, 120, 120), (), 0.9)) is None
    assert nose_offset(Face((0, 0, 120, 120), ((1, 1),) * 5, 0.9)) is None


@pytest.mark.parametrize("seconds", [0, True, 1.2, 31])
def test_invalid_timeout(seconds):
    with pytest.raises(ValueError):
        AuthSettings(30, 5, 30, 30, seconds)
