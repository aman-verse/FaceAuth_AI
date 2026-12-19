from unittest.mock import MagicMock

import numpy as np
import pytest

from scripts.lid_wake import detect


@pytest.mark.parametrize("outcome", ["success", "timeout", "error"])
def test_lid_capture(outcome):
    camera = MagicMock()
    stream = camera.__enter__.return_value
    frames = [np.ones((2, 2), dtype=np.uint8) for _ in range(7)]
    stream.read.side_effect = frames
    detector = MagicMock()
    ticks = iter(range(10))
    check = MagicMock(return_value="Blur")
    if outcome == "success":
        check.side_effect = [None, None, "Blur", None, None, None]
        assert detect(camera, detector, check, ticks.__next__)
        assert stream.read.call_count == 6
    elif outcome == "timeout":
        assert not detect(camera, detector, check, ticks.__next__)
    else:
        detector.detect.side_effect = ValueError
        with pytest.raises(ValueError):
            detect(camera, detector, check, ticks.__next__)
    camera.__exit__.assert_called_once()
    assert all(not frame.any() for frame in frames[: stream.read.call_count])


def test_read_only_vault(tmp_path):
    from faceauth.database.connection import connect
    from faceauth.database.crypto import unlock
    from faceauth.database.repository import Repository
    from faceauth.utils.config_loader import load_auth
    from scripts.lid_wake import load_profile

    path = tmp_path / "sample.sqlite3"
    db = connect(path)
    secret = "synthetic test only"
    repo = Repository(db, unlock(db, secret), load_auth())
    repo.register("sample", np.ones((15, 128), dtype=np.float32))
    db.close()
    original = path.read_bytes()
    assert load_profile(path, secret)["sample"].shape == (15, 128)
    with pytest.raises(ValueError):
        load_profile(path, "wrong")
    assert path.read_bytes() == original


@pytest.mark.parametrize("outcome", ["match", "wrong", "blur"])
def test_wake_comparison(outcome):
    from faceauth.recognition.face_matcher import Recognition
    from faceauth.utils.config_loader import load_recognition

    camera = MagicMock()
    stream = camera.__enter__.return_value
    frames = [np.ones((2, 2), dtype=np.uint8) for _ in range(7)]
    stream.read.side_effect = frames
    detector = MagicMock()
    detector.detect.return_value = [object()]
    basis = np.eye(128, dtype=np.float32)
    matcher = Recognition({"test": np.tile(basis[0], (15, 1))}, load_recognition())
    encoder = MagicMock()
    vectors = [basis[int(outcome == "wrong")].copy() for _ in frames]
    encoder.encode.side_effect = vectors
    check = MagicMock(
        side_effect=[None] * 3 + ["blur" if outcome == "blur" else None] * 1 + [None] * 3
    )
    success = detect(
        camera, detector, check, iter(range(10)).__next__, matcher=matcher, encoder=encoder
    )
    assert success == (outcome == "match")
    assert stream.read.call_count == (5 if success else 7)
    assert all(not x.any() for x in vectors[: encoder.encode.call_count])
    assert all(not x.any() for x in frames[: stream.read.call_count])
    camera.__exit__.assert_called_once()


def test_repeated_wakes_and_cancellation():
    from scripts.lid_wake import monitor

    wait = MagicMock(side_effect=[0, 0, 1])
    scan = MagicMock(side_effect=[False, True])
    assert monitor(10, True, wait, scan, lambda: True, lambda: "locked") == 1
    assert scan.call_count == 2


@pytest.mark.parametrize("before", [True, False])
def test_changed_profile_stops_watcher(before):
    from scripts.lid_wake import monitor

    scan = MagicMock(return_value=True)
    current = MagicMock(side_effect=[before, False])
    assert monitor(10, True, lambda _: 0, scan, current, lambda: "locked") == 4
    assert scan.call_count == int(before)


def test_session_excludes_duplicates(tmp_path, monkeypatch):
    import sys

    from scripts.lid_wake import single_watcher

    if sys.platform != "win32":
        pytest.skip("Windows locking")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    with single_watcher():
        with pytest.raises(RuntimeError), single_watcher():
            pass
    with single_watcher():
        pass


@pytest.mark.parametrize(
    "start,end", [("locked", "unlocked"), ("unlocked", "locked"), ("locked", "unknown")]
)
def test_discard_session_transition(start, end, capsys):
    from scripts.lid_wake import monitor

    states = iter([start, end])
    assert monitor(10, False, lambda _: 0, lambda: True, lambda: True, states.__next__) == 5
    output = capsys.readouterr().out
    assert f"before capture: {start}" in output
    assert f"after capture: {end}" in output
    assert "Face matched" not in output


def test_missing_session_skips_camera_and_rearms(capsys):
    from scripts.lid_wake import monitor

    states = iter(["unknown", "locked", "locked"])
    scan = MagicMock(return_value=True)
    wait = MagicMock(side_effect=[0, 0, 2])
    assert monitor(10, True, wait, scan, lambda: True, states.__next__) == 2
    scan.assert_called_once()
    assert capsys.readouterr().out.count("Face matched") == 1


def test_late_match_discarded_and_buffers_cleared():
    camera = MagicMock()
    frame = np.ones((2, 2), dtype=np.uint8)
    camera.__enter__.return_value.read.return_value = frame
    probe = np.ones(128, dtype=np.float32)
    encoder = MagicMock()
    encoder.encode.return_value = probe
    matcher = MagicMock()
    matcher.update.return_value.name = "sample"
    ticks = iter([0, 1, 8])
    assert not detect(
        camera, MagicMock(), lambda *_: None, ticks.__next__, matcher=matcher, encoder=encoder
    )
    assert not probe.any() and not frame.any()
    camera.__exit__.assert_called_once()


def test_windows_lid_copy(tmp_path, monkeypatch):
    import sys

    from faceauth.database import lid_profile
    from scripts.lid_wake import configure

    if sys.platform != "win32":
        pytest.skip("Windows DPAPI")
    path = tmp_path / "lid-profile.dpapi"
    samples = np.eye(128, dtype=np.float32)[:20]
    stamp = b"x" * 32
    lid_profile.save(path, {"sample": samples}, stamp)
    assert samples.tobytes() not in path.read_bytes()
    np.testing.assert_array_equal(lid_profile.load(path, stamp)["enrolled"], samples)
    with pytest.raises(ValueError):
        lid_profile.load(path, b"z" * 32)
    path.write_bytes(path.read_bytes()[:-16])
    with pytest.raises((OSError, ValueError)):
        lid_profile.load(path, stamp)
    monkeypatch.setattr(sys, "stdin", MagicMock())
    monkeypatch.setattr("builtins.input", lambda _: "REMOVE")
    configure(tmp_path / "profiles.sqlite3")
    assert not path.exists()


def test_configure_cancel_without_vault(tmp_path, monkeypatch):
    import sys

    from scripts.lid_wake import configure

    monkeypatch.setattr(sys, "stdin", MagicMock())
    monkeypatch.setattr("builtins.input", lambda _: "")
    configure(tmp_path / "profiles.sqlite3")
    assert not list(tmp_path.iterdir())
