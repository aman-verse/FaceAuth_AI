import sys
from contextlib import contextmanager
from itertools import count

import numpy as np
import pytest

from lab import vm_profile
from lab.compare_vm import compare

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows DPAPI")


def test_encrypted_reference(tmp_path):
    path = tmp_path / "test.dpapi"
    samples = np.eye(128, dtype=np.float32)[:15]
    vm_profile.save(path, samples)
    sealed = path.read_bytes()
    assert samples.tobytes() not in sealed
    np.testing.assert_array_equal(vm_profile.load(path), samples)
    with pytest.raises(FileExistsError):
        vm_profile.save(path, samples[::-1])
    assert path.read_bytes() == sealed
    path.write_bytes(sealed[:20])
    with pytest.raises((OSError, ValueError)):
        vm_profile.load(path)
    with pytest.raises(ValueError):
        vm_profile.validate(np.zeros_like(samples))


def test_separate_scans(tmp_path):
    path = tmp_path / "lab.dpapi"
    basis = np.eye(128, dtype=np.float32)
    ticks = count()
    opened = []

    @contextmanager
    def camera():
        opened.append(True)
        frames = iter(basis[0] + 0.2 * v for v in basis[1:20])

        class Stream:
            def read(self):
                return next(frames)

        yield Stream()

    def run(mode, status):
        return compare(
            status,
            camera,
            lambda v: v,
            lambda: next(ticks),
            lambda _: None,
            mode=mode,
            profile=path,
        )

    def active(_):
        return 30

    def after_logout():
        states = iter([30, 0])
        return lambda _: next(states, 0)

    assert run("verify", active) == 51
    assert run("enroll", active) == 0
    assert run("enroll", active) == 50
    assert len(opened) == 1
    assert run("verify", active) == 43
    assert len(opened) == 1
    assert run("verify", after_logout()) == 0
    assert len(opened) == 2
    path.write_bytes(b"broken")
    assert run("verify", after_logout()) == 53
    assert len(opened) == 2
