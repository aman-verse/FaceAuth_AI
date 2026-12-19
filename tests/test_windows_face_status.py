import subprocess
from unittest.mock import patch

import pytest

from lab.windows_face_status import query, report


def test_color_only_does_not_show_infrared_support():
    result = report(["Color"], False)
    assert result["infrared_streams"] == 0
    assert result["windows_face_enrolled"] is False


@pytest.mark.parametrize("streams,face", [(None, True), ("Color", False), ([], "false")])
def test_unknown_is_not_reported_as_absent(streams, face):
    assert "Incomplete" in report(streams, face)["finding"]


def test_enrollment_is_not_a_completed_sign_in():
    result = report(["Color", "Infrared"], True)
    assert result["infrared_streams"] == 1
    assert "Sign-in has not been tested" in result["finding"]


def test_timeout_has_no_fallback_to_capture(monkeypatch):
    monkeypatch.setenv("SystemRoot", "C:/Windows")
    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("test", 20)) as run:
        assert query("test") is None
        run.assert_called_once()
