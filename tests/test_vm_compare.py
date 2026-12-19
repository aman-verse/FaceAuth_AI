from collections import Counter
from contextlib import contextmanager

import numpy as np
import pytest

from lab.compare_vm import compare, scan_summary


def test_lock_quality_summary():
    counts = Counter([None, "Move closer", "Adjust lighting", "Move closer"])
    assert scan_summary(counts) == "Usable frames: 1/4. Most common rejection: Move closer (2)"
    assert scan_summary(Counter()) == "Usable frames: 0/0"
    assert scan_summary(Counter([None])) == "Usable frames: 1/1"


@pytest.mark.parametrize(
    "scenario,expected",
    [
        ("match", 0),
        ("transition", 0),
        ("media_busy", 0),
        ("access_denied", 44),
        ("missing_device", 44),
        ("other", 46),
        ("interrupted", 46),
        ("unusable", 45),
        ("early_login", 44),
        ("still_active", 43),
        ("no_console", 41),
        ("no_reference", 42),
    ],
)
def test_lab_comparison(scenario, expected):
    now = 0
    phase = 0
    closed = []
    frames = 0
    basis = np.eye(128, dtype=np.float32)

    def clock():
        nonlocal now
        now += 0.5
        return now

    progress = []

    def status(check_device):
        if closed and check_device:
            if scenario == "access_denied":
                return 33
            if scenario == "missing_device":
                return 22
            if scenario == "media_busy" and len(progress) < 22:
                return 21
        if scenario == "transition" and closed and check_device and len(progress) < 20:
            progress.append("device transition")
            return 32
        if scenario == "no_console":
            return 32
        if not closed or scenario == "still_active":
            return 30
        if scenario == "early_login" and phase == 2 and frames == 5:
            return 30
        return 0

    @contextmanager
    def camera():
        nonlocal phase, frames
        phase += 1
        frames = 0

        class Stream:
            def read(self):
                nonlocal frames
                frames += 1
                if phase == 1:
                    if scenario == "no_reference":
                        return None
                    return basis[0] + 0.2 * basis[frames]
                if scenario == "unusable" or scenario == "interrupted" and frames % 5 == 0:
                    return None
                return basis[int(scenario == "other")]

        try:
            yield Stream()
        finally:
            closed.append(phase)

    assert (
        compare(status, camera, lambda x: x, clock, lambda _: None, progress.append) == expected
    )
    assert closed == list(range(1, phase + 1))
    if expected == 0:
        assert frames == 5
        assert progress.index("Accepted 15 of 15") < progress.index("Ready for sign-out")
        assert progress.index("Signed out") < progress.index("Second camera opened")
    if scenario in ("no_console", "no_reference"):
        assert "Ready for sign-out" not in progress
    if scenario in ("access_denied", "missing_device"):
        assert phase == 1
        assert progress[-1].endswith("33" if scenario == "access_denied" else "22")


@pytest.mark.parametrize(
    "case,expected",
    [
        ("match", 0),
        ("signout", 44),
        ("denied", 44),
        ("timeout", 43),
        ("unlock", 44),
        ("wrong", 46),
    ],
)
def test_lock_scan(case, expected, monkeypatch):
    from itertools import count
    from pathlib import Path
    from unittest.mock import Mock

    from lab import vm_profile
    from lab.compare_vm import ACTIVE, LOCKED

    basis = np.eye(128, dtype=np.float32)
    load = Mock(return_value=np.tile(basis[0], (15, 1)))
    monkeypatch.setattr(vm_profile, "load", load)
    ticks = count()
    scans = []
    progress = []

    def status(camera):
        if not progress or case == "timeout":
            return ACTIVE
        if case == "signout":
            return 0
        if case == "denied":
            return 33
        if case == "unlock" and len(scans) == 5:
            return ACTIVE
        return LOCKED

    @contextmanager
    def open_camera():
        assert "Console locked" in progress

        class Stream:
            def read(self):
                scans.append(1)
                return basis[int(case == "wrong")]

        yield Stream()

    assert (
        compare(
            status,
            open_camera,
            lambda x: x,
            lambda: next(ticks),
            lambda _: None,
            progress.append,
            mode="lock",
            profile=Path(__file__),
        )
        == expected
    )
    if case in {"timeout", "signout", "denied"}:
        load.assert_not_called()
        assert not scans
    if case == "match":
        assert len(scans) == 5
    if case == "unlock":
        assert progress[-1] == "After frame: Console unlocked (30)"


def test_media_guard_does_not_probe_camera_during_stream():
    from unittest.mock import Mock, call

    from lab.compare_vm import media_state

    guard = Mock()
    guard.lab_status.side_effect = [30, 30, 33]
    assert media_state(guard, True) == 30
    assert media_state(guard, False) == 30
    assert media_state(guard, False) == 33
    assert guard.lab_status.call_args_list == [call(True), call(False), call(False)]


@pytest.mark.parametrize(
    "events,expected,scans",
    [
        ([(35, 0)], 41, 0),
        ([(30, 0), (30, 5), (30, 5)], 43, 0),
        ([(30, 0), (35, 0), (35, 0), (35, 3), (35, 3)], 0, 2),
        ([(30, 0), (35, 0), (30, 0), (35, 0), (35, 0)], 0, 2),
        ([(30, 0), (35, 0), (35, 3), (35, 6), (35, 9)], 0, 3),
        ([(30, 0), (33, 0)], 44, 0),
        ([(30, 0), (35, 600)], 43, 0),
    ],
)
def test_watch(events, expected, scans):
    from unittest.mock import Mock

    from lab.compare_vm import watch

    index = 0

    def advance(_):
        nonlocal index
        index += 1

    scan = Mock(return_value=0)
    result = watch(
        lambda _: events[index][0],
        scan,
        lambda _: None,
        lambda: events[index][1],
        lambda: 601 if index == len(events) - 1 else index + events[index][1],
        advance,
    )
    assert result == expected
    assert scan.call_count == scans
