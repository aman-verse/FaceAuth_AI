"""Consent-based, one-run comparison for the offline VirtualBox lab only."""

import ctypes
import os
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic, sleep

import cv2
import numpy as np

from faceauth.camera.camera_manager import CameraError, CameraManager
from faceauth.detection.face_detector import FaceDetector, rejection_reason
from faceauth.recognition.face_encoder import FaceEncoder
from faceauth.recognition.face_matcher import Recognition
from faceauth.services.enrollment_service import Enrollment
from faceauth.utils.config_loader import CameraSettings, RecognitionSettings
from lab import vm_profile

SETTINGS = RecognitionSettings(0.363, 5, 15)
ACTIVE = 30
SIGNED_OUT = 0
LOCKED = 35


def compare(
    status,
    camera,
    encode,
    clock=monotonic,
    wait=sleep,
    report=lambda _: None,
    *,
    mode="temporary",
    profile=None,
):
    """Use an in-memory or explicitly enrolled VM reference. No Windows credentials."""
    reference = Enrollment(SETTINGS)
    samples = None
    try:
        lock_check = mode in ("lock", "triggered")
        expected = LOCKED if lock_check else SIGNED_OUT
        saved = mode in ("verify", "lock", "triggered")
        triggered = mode == "triggered"
        if status(not triggered) != (LOCKED if triggered else ACTIVE):
            return 41
        if mode not in ("temporary", "enroll", "verify", "lock", "triggered"):
            raise ValueError("Unknown mode")
        if mode == "enroll" and profile.exists():
            return 50
        if saved and not profile.is_file():
            return 51
        if not saved:
            report("Opening initial camera")
            with camera() as stream:
                deadline = clock() + 35
                while not reference.complete:
                    if clock() >= deadline or status(False) != ACTIVE:
                        return 42
                    vector = encode(stream.read())
                    if vector is not None:
                        count = len(reference.samples)
                        reference.add(vector, clock())
                        if len(reference.samples) != count:
                            report(f"Accepted {count + 1} of 15")

            samples = np.stack(reference.samples)
            if mode == "enroll":
                if status(False) != ACTIVE:
                    return 42
                try:
                    vm_profile.save(profile, samples)
                except (OSError, ValueError):
                    return 52
                report("Encrypted VM profile saved")
                return 0
        if not triggered:
            report("Ready for lock" if lock_check else "Ready for sign-out")
        deadline = clock() + 90
        while True:
            current = status(False)
            if current == expected:
                break
            if lock_check and current != ACTIVE:
                report(f"Cannot verify original session: {current}")
                return 44
            if clock() >= deadline:
                return 43
            wait(0.5)
        report("Console locked" if lock_check else "Signed out")
        # The console may briefly disappear as the sign-in screen initializes.
        for _ in range(20):
            wait(1)
            state = status(True)
            if state == expected:
                break
            report(f"Before second camera: status {state}")
            if lock_check or state not in (21, 22, 31, 32):
                return 44
        else:
            return 44
        if status(False) != expected:
            report("Console changed before reopening")
            return 44
        if saved:
            try:
                samples = vm_profile.load(profile)
            except (OSError, ValueError):
                return 53
            report("Encrypted VM profile loaded")
            if status(False) != expected:
                return 44
        report("Opening lock scan" if lock_check else "Opening second camera")
        matcher = Recognition({"reference": samples}, SETTINGS)
        usable = False

        def session_ok(stage):
            state = status(False)
            if state == expected:
                return True
            reason = {
                0: "Signed out",
                30: "Console unlocked" if lock_check else "Signed in",
                31: "Unexpected session",
                32: "Console changed or unavailable",
                33: "Session query failed",
                34: "Logon changed or lock status unavailable",
            }.get(state, "Unexpected Windows status")
            report(f"{stage}: {reason} ({state})")
            return False

        with camera() as stream:
            report("Lock scan started" if lock_check else "Second camera opened")
            deadline = clock() + 25
            while clock() < deadline:
                if not session_ok("Before frame"):
                    return 44
                vector = encode(stream.read())
                if not session_ok("After frame"):
                    return 44
                if clock() >= deadline:
                    break
                if vector is None:
                    matcher.reset()
                    continue
                usable = True
                if matcher.update(vector).name:
                    return 0 if session_ok("Final check") else 44
            return 46 if usable else 45
    finally:
        for vector in reference.samples:
            vector.fill(0)
        if samples is not None:
            samples.fill(0)


def media_state(guard, camera):
    if not camera:
        # Never re-enumerate Media Foundation devices during a live stream.
        return guard.lab_status(False)
    with ThreadPoolExecutor(max_workers=1) as worker:
        return worker.submit(guard.lab_status, True).result()


def sleep_seconds():
    """Estimate cumulative guest sleep, excluding ordinary scheduling delays."""
    kernel = ctypes.windll.kernel32
    awake = ctypes.c_ulonglong()
    kernel.GetTickCount64.restype = ctypes.c_ulonglong
    if not kernel.QueryUnbiasedInterruptTime(ctypes.byref(awake)):
        raise ctypes.WinError()
    return kernel.GetTickCount64() / 1000 - awake.value / 10_000_000


def watch(status, scan, report, slept=sleep_seconds, clock=monotonic, wait=sleep):
    if status(False) != ACTIVE:
        return 41
    deadline = clock() + 600
    baseline = slept()
    previous = ACTIVE
    attempts = 0
    result = 43
    report("Watching for lock or locked resume")
    while clock() < deadline:
        wait(0.5)
        state = status(False)
        if state not in (ACTIVE, LOCKED):
            return 44
        current = slept()
        resumed = current - baseline >= 1
        baseline = current
        if clock() >= deadline:
            break
        if state == LOCKED and (previous == ACTIVE or resumed):
            attempts += 1
            event = "resume" if resumed else "lock"
            report(f"Scan {attempts} on {event}")
            result = scan()
            report(f"Scan {attempts} result: {result}")
            if attempts == 3 or result not in (0, 45, 46):
                break
        previous = state
    return result


def scan_summary(counts):
    total = sum(counts.values())
    rejected = counts.copy()
    usable = rejected.pop(None, 0)
    summary = f"Usable frames: {usable}/{total}"
    if rejected:
        reason, count = rejected.most_common(1)[0]
        summary += f". Most common rejection: {reason} ({count})"
    return summary


def main():
    if sys.argv[1:] not in (
        ["--self-test"],
        ["--vm-compare"],
        ["--enroll"],
        ["--verify"],
        ["--lock"],
        ["--watch"],
    ):
        return 20
    guard = ctypes.CDLL(str(Path(sys._MEIPASS) / "LabGuard.dll"))
    guard.lab_status.argtypes = [ctypes.c_int]
    guard.lab_status.restype = ctypes.c_int
    if sys.argv[1] != "--self-test" and guard.lab_status(False) != ACTIVE:
        return 41
    detector = FaceDetector(0.85)
    encoder = FaceEncoder()
    if sys.argv[1] == "--self-test":
        test = b"non-biometric test"
        sealed = vm_profile.dpapi(test, decrypt=False)
        if vm_profile.dpapi(sealed, decrypt=True) != test:
            return 52
        return 0 if guard.lab_status(False) == 20 else 20

    console = ctypes.c_uint32()
    logon = ctypes.c_int64()
    guard.lab_lock_state.argtypes = [
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.POINTER(ctypes.c_int64),
    ]
    guard.lab_lock_state.restype = ctypes.c_int

    def check(camera):
        state = media_state(guard, camera)
        if mode in ("lock", "watch") and state == ACTIVE:
            return guard.lab_lock_state(ctypes.byref(console), ctypes.byref(logon))
        return state

    quality = Counter()

    def encode(frame):
        try:
            faces = detector.detect(frame)
            reason = rejection_reason(frame, faces)
            if mode in ("lock", "watch"):
                quality[reason] += 1
            if reason is None:
                return encoder.encode(frame, faces[0])
            return None
        finally:
            frame.fill(0)

    def camera():
        def open_msmf(index, backend):
            if backend != cv2.CAP_MSMF:
                raise CameraError("Only Media Foundation is enabled.")
            return cv2.VideoCapture(index, backend)

        return CameraManager(CameraSettings(0, 640, 480, 30), open_msmf)

    path = Path(os.environ["LOCALAPPDATA"]) / "FaceAuth_AI" / "comparison-status.txt"

    mode = {
        "--vm-compare": "temporary",
        "--enroll": "enroll",
        "--verify": "verify",
        "--lock": "lock",
        "--watch": "watch",
    }[sys.argv[1]]
    path = path.with_name(f"{mode}-status.txt")

    def report(message):
        with path.open("a", encoding="ascii") as out:
            print(message, file=out)

    def scan():
        quality.clear()
        result = compare(
            check,
            camera,
            encode,
            report=report,
            mode="triggered" if mode == "watch" else mode,
            profile=path.with_name("vm-face-v1.dpapi"),
        )
        if mode in ("lock", "watch") and result in (45, 46):
            report(scan_summary(quality))
        return result

    path.write_text("VM comparison started\n", encoding="ascii")
    try:
        result = watch(check, scan, report) if mode == "watch" else scan()
    except CameraError:
        result = 47
    except (OSError, ValueError, cv2.error):
        result = 48
    report(f"Exit code {result}")
    return result


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CameraError:
        sys.exit(47)
    except (OSError, ValueError, cv2.error):
        sys.exit(48)
