"""Offscreen desktop tests with isolated data and a simulated camera."""

import csv
import os
import time
from contextlib import closing
from unittest.mock import MagicMock, Mock

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from faceauth.database.connection import connect
from faceauth.detection.face_detector import Face
from faceauth.ui import worker
from faceauth.ui.history_page import export_csv
from faceauth.ui.main_window import MainWindow, Welcome, Workspace
from faceauth.ui.settings_page import SettingsPage
from faceauth.utils.config_loader import DEFAULT_CONFIG, load_settings


@pytest.fixture(scope="module")
def app():
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    instance = QApplication.instance() or QApplication([])
    instance.setStyle("Fusion")
    return instance


def pump(app, condition):
    deadline = time.monotonic() + 6
    while not condition():
        app.processEvents()
        time.sleep(0.005)
        assert time.monotonic() < deadline
    app.processEvents()


@pytest.fixture
def window(app, database_file, monkeypatch):
    monkeypatch.setattr("faceauth.ui.main_window.confirm", lambda *_: True)
    with closing(connect(database_file)) as db:
        win = MainWindow(database_file, db)
        win.show()
        page = win.centralWidget()
        page.password.setText("synthetic fixture")
        page.repeat.setText("mismatch")
        page.enter.click()
        assert "match" in page.error.text()
        page.repeat.setText("synthetic fixture")
        page.enter.click()
        app.processEvents()
        assert isinstance(win.centralWidget(), Workspace)
        yield win
        win.close()
        pump(app, lambda: not win.isVisible())


@pytest.fixture
def simulated(monkeypatch):
    device = MagicMock()
    frame = np.random.default_rng(42).integers(0, 256, (160, 160, 3), dtype=np.uint8)
    device.__enter__.return_value.read.side_effect = frame.copy
    monkeypatch.setattr(worker, "CameraManager", Mock(return_value=device))
    detector = Mock()
    monkeypatch.setattr(worker, "FaceDetector", Mock(return_value=detector))
    encoder = Mock()
    monkeypatch.setattr(worker, "FaceEncoder", Mock(return_value=encoder))
    return device, detector, encoder


@pytest.mark.parametrize("face_only", [False, True])
def test_capture_save_authenticate_and_lock(window, simulated, monkeypatch, app, face_only):
    device, detector, encoder = simulated

    def pose(move):
        return [
            Face(
                (10, 10, 120, 120),
                ((45, 55), (95, 55), (70 + move, 77), (50, 105), (90, 105)),
                0.95,
            )
        ]

    monkeypatch.setattr("faceauth.liveness.liveness_detector.secrets.choice", lambda _: "LEFT")
    monkeypatch.setattr("faceauth.recognition.session.perf_counter", iter(range(20)).__next__)
    detector.detect.side_effect = [pose(0)] * 27 + [pose(12)] * 3 + [pose(0)] * 5
    eye = np.eye(128, dtype=np.float32)
    encoder.encode.side_effect = [eye[0] + 0.2 * r for r in eye[1:21]] + [eye[0]] * 15
    space = window.centralWidget()
    form = space.enroll
    form.name.setText("Sam")
    form.capture.click()
    assert "Consent" in form.feedback.text()
    worker.CameraManager.assert_not_called()
    form.consent.setChecked(True)
    form.capture.click()
    pump(app, lambda: space.worker is None)
    assert form.commit.isVisible()
    assert form.progress.value() == 20
    assert not space.repo.users()
    form.commit.click()
    assert "successful" in form.feedback.text()
    assert "Sam" in space.repo.profiles()
    space.links["Dashboard"].click()
    assert space.stack.currentWidget() is space.verify
    assert not space.verify.face_only.isChecked()
    if face_only:
        detector.detect.side_effect = [pose(0)] * 15
        space.verify.face_only.click()
        assert "photo" in space.verify.instructions.text()
    space.verify.capture.click()
    assert not space.verify.face_only.isEnabled()
    pump(app, lambda: space.worker is None)
    assert space.stack.currentWidget() is space.dashboard
    assert space.verify.face_only.isEnabled()
    assert ("Face only" if face_only else "Head turn passed") in space.dashboard.result.text()
    assert space.dashboard.metrics[1].text() == "1"
    assert device.__exit__.call_count == 2
    space.locked.emit()
    app.processEvents()
    login = window.centralWidget()
    assert isinstance(login, Welcome) and not login.fresh
    login.password.setText("synthetic fixture")
    login.enter.click()
    assert window.centralWidget().stack.currentWidget() is window.centralWidget().verify


@pytest.mark.parametrize("action", ["cancel", "close", "minimize"])
def test_interrupt_capture(window, simulated, app, action):
    device, detector, _ = simulated
    detector.detect.return_value = []
    space = window.centralWidget()
    form = space.enroll
    form.name.setText("Sam")
    form.consent.setChecked(True)
    form.capture.click()
    pump(app, lambda: form.preview.isVisible())
    assert "active" in space.camera.text()
    if action == "cancel":
        form.stop.click()
    elif action == "minimize":
        window.showMinimized()
    else:
        window.close()
    pump(app, lambda: space.worker is None)
    assert not space.repo.users()
    assert space.pending is None
    device.__exit__.assert_called_once()


def test_profiles_and_history(window, monkeypatch, database_file):
    space = window.centralWidget()
    repo = space.repo
    repo.register("Sam", np.eye(128)[:20])
    repo.record(repo.users()[0]["user_id"], None, 0.9, liveness="passed")
    repo.record(None, "Canceled", None)
    space.go("History")
    history = space.history
    assert history.view.rowCount() == 2
    history.filter.setCurrentIndex(1)
    history.query.setText("sam")
    path = database_file.with_suffix(".csv")
    export_csv(path, history.visible_rows)
    with path.open(encoding="utf-8-sig") as stream:
        rows = list(csv.reader(stream))
    assert len(rows) == 2 and rows[1][1] == "Sam"
    monkeypatch.setattr("faceauth.ui.history_page.confirm", lambda *_: True)
    history.clear()
    assert not repo.history()
    space.go("Profiles")
    space.users.view.selectRow(0)
    space.users.toggle.click()
    assert not repo.profiles()
    space.users.view.selectRow(0)
    monkeypatch.setattr("faceauth.ui.overview.confirm", lambda *_: False)
    space.users.delete.click()
    assert repo.users()
    monkeypatch.setattr("faceauth.ui.overview.confirm", lambda *_: True)
    space.users.delete.click()
    assert not repo.users()


def test_settings_atomic_validation(app, repo, database_file):
    path = database_file.with_suffix(".json")
    original = DEFAULT_CONFIG.read_bytes()
    path.write_bytes(original)
    page = SettingsPage(repo, path)
    page.fields["camera", "index"].setValue(3)
    page.fields["authentication", "timeout_seconds"].setValue(1)
    page.save()
    assert path.read_bytes() == original
    page.fields["authentication", "timeout_seconds"].setValue(30)
    page.save()
    assert load_settings(path).index == 3
