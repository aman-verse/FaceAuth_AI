from unittest.mock import Mock

import numpy as np
import pytest

import main


def fake_menu(monkeypatch, answers, preview):
    monkeypatch.setattr(main, "FaceEncoder", Mock())
    monkeypatch.setattr(main, "preview", preview)
    monkeypatch.setattr("builtins.input", Mock(side_effect=answers))
    main.recognition_menu(None)


def test_consent_and_empty_gallery(monkeypatch):
    preview = Mock()
    fake_menu(monkeypatch, ["r", "e", "Alex", "no", "q"], preview)
    preview.assert_not_called()


def collect(*, seconds, session):
    if session.enrollment:
        settings = session.settings
        eye = np.eye(128)
        for i in range(settings.sample_count):
            session.enrollment.add(eye[0] + 0.2 * eye[i + 1], i)
        return session.enrollment.complete
    assert list(session.matcher.profiles) == ["Alex"]
    return False


@pytest.mark.parametrize("cancel", [True, False])
def test_discard(monkeypatch, cancel):
    preview = Mock(return_value=False) if cancel else Mock(side_effect=collect)
    actions = ["e", "Alex", "YES"] + ([] if cancel else ["discard"]) + ["r", "q"]
    fake_menu(monkeypatch, actions, preview)
    assert preview.call_count == 1


def test_register_recognize_delete(monkeypatch):
    preview = Mock(side_effect=collect)
    fake_menu(
        monkeypatch, ["e", "Alex", "YES", "SAVE", "r", "d", "Alex", "DELETE", "r", "q"], preview
    )
    assert preview.call_count == 2
