from unittest.mock import MagicMock, Mock

import numpy as np
import pytest

import main
from faceauth.authentication.auth_service import authenticate
from faceauth.camera.camera_manager import CameraError
from faceauth.detection.face_detector import Face

SAMPLE = np.eye(128, dtype=np.float32)[0]


def pose(offset=0):
    points = ((45, 55), (95, 55), (70 + offset, 77), (50, 105), (90, 105))
    return Face((10, 10, 120, 120), points, 0.95)


FACE = pose()
FRAME = np.random.default_rng(42).integers(0, 256, (160, 160, 3), dtype=np.uint8)


@pytest.fixture
def enrolled(repo):
    repo.register("Sam", np.stack([SAMPLE] * 20))
    return repo


def scan(*, seconds, session):
    assert seconds == 30
    count = session.settings.required_consecutive_frames
    turn = pose(12 if session.liveness.direction == "LEFT" else -12)
    for face in [FACE] * (count + 2) + [turn] * 3 + [FACE] * count:
        session.process(FRAME.copy(), [face])
    return True


def test_success(enrolled):
    encoder = Mock()
    encoder.encode.return_value = SAMPLE
    assert authenticate(enrolled, encoder, scan)[0]
    event = enrolled.history()[0]
    assert event["username"] == "Sam"
    assert event["authentication_status"] == "success"
    assert event["liveness_status"] == "passed"
    assert event["similarity_score"] == pytest.approx(1)


def test_unknown_timeout_then_camera_failure_and_cooldown(enrolled, monkeypatch):
    monkeypatch.setattr("faceauth.database.repository.time", lambda: 100)
    encoder = Mock()
    encoder.encode.return_value = np.eye(128)[1]

    def timeout(**kwargs):
        scan(**kwargs)
        kwargs["session"].timed_out = True
        return False

    assert authenticate(enrolled, encoder, timeout, 60) == (False, "Timeout. Unknown face")
    camera = Mock(side_effect=CameraError("device"))
    assert not authenticate(enrolled, encoder, camera)[0]
    assert len(enrolled.history()) == 2
    assert enrolled.history()[0]["username"] is None
    enrolled.clear_history()
    assert enrolled.cooldown() == 30
    assert not authenticate(enrolled, encoder, camera)[0]
    camera.assert_called_once()
    monkeypatch.setattr("faceauth.database.repository.time", lambda: 131)
    encoder.encode.return_value = SAMPLE
    assert authenticate(enrolled, encoder, scan)[0]


def test_cancel_and_disabled_during_attempt(enrolled):
    encoder = Mock()
    encoder.encode.return_value = SAMPLE
    assert authenticate(enrolled, encoder, Mock(return_value=False)) == (False, "Canceled")

    def disable(**kwargs):
        scan(**kwargs)
        enrolled.set_active("Sam", False)
        return True

    assert not authenticate(enrolled, encoder, disable)[0]
    assert enrolled.history()[0]["authentication_status"] == "failure"


def test_no_profiles(repo):
    preview = Mock()
    assert not authenticate(repo, Mock(), preview)[0]
    preview.assert_not_called()


def test_dashboard_only_for_match(enrolled, monkeypatch):
    encoder = Mock()
    encoder.encode.return_value = SAMPLE
    monkeypatch.setattr(main, "FaceEncoder", lambda: encoder)
    monkeypatch.setattr("builtins.input", Mock(side_effect=["a", "a", "q"]))
    dashboard = Mock()
    monkeypatch.setattr(main, "dashboard", dashboard)
    calls = iter([False, True])
    monkeypatch.setattr(main, "preview", lambda **kwargs: next(calls) and scan(**kwargs))
    main.app_menu(enrolled, None)
    dashboard.assert_called_once_with(enrolled)
    assert len(enrolled.history()) == 2


def test_two_launches_with_simulated_video(database_file, monkeypatch, capsys):
    monkeypatch.setattr(main, "database_path", lambda: database_file)
    monkeypatch.setattr(main.sys, "stdin", Mock(isatty=lambda: True))
    monkeypatch.setattr(main.sys, "argv", ["main.py", "--app"])
    monkeypatch.setattr(main, "getpass", Mock(return_value="test fixture phrase"))
    monkeypatch.setattr(
        "builtins.input",
        Mock(
            side_effect=[
                "e",
                "Sam",
                "YES",
                "SAVE",
                "q",
                "a",
                "",
                "h",
                "d",
                "Sam",
                "DELETE",
                "a",
                "q",
            ]
        ),
    )
    camera = MagicMock()
    camera.__enter__.return_value.read.side_effect = FRAME.copy
    monkeypatch.setattr(main, "CameraManager", Mock(return_value=camera))
    detector = Mock()
    monkeypatch.setattr("faceauth.liveness.liveness_detector.secrets.choice", lambda _: "RIGHT")
    detector.detect.side_effect = [[FACE]] * 27 + [[pose(-12)]] * 3 + [[FACE]] * 5
    monkeypatch.setattr(main, "FaceDetector", Mock(return_value=detector))
    encoder = Mock()
    encoder.encode.side_effect = [SAMPLE + 0.2 * row for row in np.eye(128)[1:21]] + [
        SAMPLE
    ] * 15
    monkeypatch.setattr(main, "FaceEncoder", Mock(return_value=encoder))
    monkeypatch.setattr("faceauth.recognition.session.perf_counter", iter(range(20)).__next__)
    display = Mock()
    display.error = main.cv2.error
    display.getTextSize.return_value = ((330, 14), 4)
    display.waitKey.return_value = -1
    display.getWindowProperty.return_value = 1
    monkeypatch.setattr(main, "cv2", display)
    assert main.main() == 0
    assert "Profile saved" in capsys.readouterr().out
    assert main.main() == 0
    output = capsys.readouterr().out
    assert "Demo unlocked for Sam" in output
    assert "1 passed" in output
    assert "liveness=passed" in output
    assert "No active profiles" in output
    assert camera.__exit__.call_count == 2
    assert any("YOUR RIGHT" in call.args[1] for call in display.putText.call_args_list)


def test_match_without_motion_is_denied(enrolled):
    encoder = Mock()
    encoder.encode.return_value = SAMPLE

    def stationary(*, seconds, session):
        for _ in range(20):
            session.process(FRAME.copy(), [FACE])
        assert session.result.name == "Sam"
        return True

    assert authenticate(enrolled, encoder, stationary) == (False, "Head turn incomplete")
    assert enrolled.history()[0]["liveness_status"] == "incomplete"
    assert authenticate(enrolled, encoder, scan)[0]


def test_face_only_requires_stable_match(enrolled):
    encoder = Mock()
    encoder.encode.return_value = SAMPLE

    def stationary(*, seconds, session):
        assert session.liveness is None
        for _ in range(frames):
            session.process(FRAME.copy(), [FACE])
        return True

    frames = 1
    assert not authenticate(enrolled, encoder, stationary, face_only=True)[0]
    frames = 20
    assert authenticate(enrolled, encoder, stationary, face_only=True)[0]
    assert enrolled.history()[0]["liveness_status"] == "face_only"


def test_liveness_timeout_recorded(enrolled, monkeypatch):
    encoder = Mock()
    encoder.encode.return_value = SAMPLE
    clock = Mock(return_value=0)
    monkeypatch.setattr("faceauth.liveness.liveness_detector.monotonic", clock)

    def expired(*, seconds, session):
        for _ in range(8):
            session.process(FRAME.copy(), [FACE])
        clock.return_value = 15
        session.process(FRAME.copy(), [])
        return False

    assert authenticate(enrolled, encoder, expired) == (False, "Head turn timed out")
    assert enrolled.history()[0]["liveness_status"] == "timeout"
