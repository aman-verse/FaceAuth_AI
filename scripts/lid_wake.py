"""HP Modern Standby lid checks in the signed-in desktop session."""

import argparse
import ctypes
import hashlib
import sqlite3
import subprocess
import sys
from contextlib import closing, contextmanager
from getpass import getpass
from pathlib import Path
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

QUERY = (
    "*[System[Provider[@Name='Microsoft-Windows-Kernel-Power'] and EventID=507] "
    "and EventData[Data[@Name='Reason']='15' and Data[@Name='LidOpenState']='true']]"
)

# EventLogWatcher starts at the end of the log. No historical camera triggers.
WATCH = """
$ErrorActionPreference = 'Stop'
$q = [System.Diagnostics.Eventing.Reader.EventLogQuery]::new(
    'System', [System.Diagnostics.Eventing.Reader.PathType]::LogName, "QUERY")
$w = [System.Diagnostics.Eventing.Reader.EventLogWatcher]::new($q)
try {
    $null = Register-ObjectEvent $w EventRecordWritten -SourceIdentifier Lid
    $w.Enabled = $true
    $start = [DateTime]::UtcNow
    Write-Host 'Ready. Waiting for a new lid wake. Ctrl+C cancels.'
    while (([DateTime]::UtcNow - $start).TotalSeconds -lt LIMIT) {
        $event = Wait-Event -SourceIdentifier Lid -Timeout 1
        if (!$event) { continue }
        $record = $event.SourceEventArgs.EventRecord
        if (!$record) { throw 'Windows event subscription failed' }
        try {
            $stamp = $record.TimeCreated.ToUniversalTime()
            $now = [DateTime]::UtcNow
            if ($stamp -ge $start -and $stamp -le $now -and
                ($now-$stamp).TotalSeconds -lt 10 -and
                ($now-$start).TotalSeconds -lt LIMIT) { exit 0 }
        } finally {
            $record.Dispose()
            Remove-Event -EventIdentifier $event.EventIdentifier
        }
    }
    exit 2
} finally {
    Unregister-Event -SourceIdentifier Lid -ErrorAction SilentlyContinue
    $w.Dispose()
}
"""


def wait_for_lid(seconds):
    command = WATCH.replace("QUERY", QUERY).replace("LIMIT", str(seconds))
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        check=False,
    ).returncode


def detect(camera, detector, check, clock=monotonic, *, matcher=None, encoder=None):
    # Include camera initialization in the deadline. A delayed frame can
    # complete after the last pre-read check, especially on standby resume.
    deadline = clock() + 8
    with camera as stream:
        count = 0
        while clock() < deadline:
            frame = stream.read()
            try:
                faces = detector.detect(frame)
                reason = check(frame, faces)
                if matcher is not None:
                    if reason is not None:
                        matcher.reset()
                        continue
                    vector = encoder.encode(frame, faces[0])
                    try:
                        if matcher.update(vector).name is not None:
                            return clock() < deadline
                    finally:
                        vector.fill(0)
                    continue
                count = count + 1 if reason is None else 0
                if count >= 3:
                    return clock() < deadline
            finally:
                frame.fill(0)
    return False


def load_profile(path, secret):
    from faceauth.database.crypto import unlock
    from faceauth.database.repository import Repository
    from faceauth.utils.config_loader import load_auth

    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        if not db.execute("SELECT 1 FROM vault WHERE id=1").fetchone():
            raise ValueError("No enrolled vault.")
        if db.execute("SELECT count(*) FROM users WHERE is_active=1").fetchone()[0] != 1:
            raise ValueError("This test requires exactly one active profile.")
        return Repository(db, unlock(db, secret), load_auth(), prune=False).profiles()


def enrollment_stamp(path):
    """Invalidate cached samples on profile deletion, disablement or replacement."""
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute(
            "SELECT user_id,username,model_version,embedding_data FROM users "
            "JOIN face_embeddings USING(user_id) WHERE is_active=1 ORDER BY embedding_id"
        )
        digest = hashlib.sha256()
        for row in rows:
            digest.update(repr(row).encode())
        return digest.digest()


@contextmanager
def single_watcher():
    import msvcrt

    from faceauth.database.connection import database_path

    with database_path().with_name("lid-session.lock").open("a+b") as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("Cannot start a second lid watcher.") from exc
        yield


def session_state():
    """Read only the header of WTSINFOEXW for this Windows session."""
    if sys.platform != "win32":
        return "unknown"
    kernel = ctypes.WinDLL("kernel32")
    wts = ctypes.WinDLL("wtsapi32")
    session = ctypes.c_uint32()
    if not kernel.ProcessIdToSessionId(kernel.GetCurrentProcessId(), ctypes.byref(session)):
        return "unknown"
    if kernel.WTSGetActiveConsoleSessionId() != session.value:
        return "unknown"
    ptr = ctypes.c_void_p()
    size = ctypes.c_uint32()
    # WTSSessionInfoEx = 25. The level-one union is aligned to 8 bytes.
    if not wts.WTSQuerySessionInformationW(
        None, session, 25, ctypes.byref(ptr), ctypes.byref(size)
    ):
        return "unknown"
    try:
        if not ptr.value or size.value < 20:
            return "unknown"
        level, _, sid, state, flags = (ctypes.c_uint32 * 5).from_address(ptr.value)
        if level != 1 or sid != session.value or state != 0:
            return "unknown"
        return {0: "locked", 1: "unlocked"}.get(flags, "unknown")
    finally:
        wts.WTSFreeMemory(ptr)


def monitor(seconds, repeat, wait, scan, current, state=session_state):
    while True:
        result = wait(2147483647 if repeat else seconds)
        if result:
            print("No lid wake before timeout." if result == 2 else "Subscription failed.")
            return result
        if not current():
            print("Enrollment changed. Restart FaceAuth Lid Watch.")
            return 4
        before = state()
        print(f"Lid wake detected. Windows before capture: {before}.")
        if before not in ("locked", "unlocked"):
            print("Windows session unavailable. Camera stayed off.")
            if repeat:
                continue
            return 5
        matched = scan()
        after = state()
        print(f"Windows after capture: {after}.")
        if not current():
            print("Enrollment changed. Discarding result.")
            return 4
        if after != before:
            print("Windows session changed or became unavailable. Discarding result.")
            if repeat:
                continue
            return 5
        if matched:
            print("Face matched the enrolled profile. Windows sign-in unchanged.")
        else:
            print("No stable face match.")
        if not repeat:
            return 0 if matched else 3


def configure(path):
    from faceauth.database import lid_profile

    if not sys.stdin.isatty():
        raise ValueError("Use an interactive terminal.")
    cache = path.with_name("lid-profile.dpapi")
    print("FaceAuth Lid Watch - optional setup for future Windows sessions")
    print("After Windows sign-in, check your face on lid wakes without an app prompt.")
    print("This cannot unlock Windows. No password or PIN will be saved.")
    print("SAVE creates a separate Windows-protected copy of the active face template.")
    print("Programs running as your Windows account may decrypt it.")
    print("The copy remains until REMOVE, even if you delete the original.")
    choice = input("Type SAVE or REMOVE, or press Enter to cancel > ").strip()
    if choice == "REMOVE":
        cache.unlink(missing_ok=True)
        print("Watcher copy removed. Close any running watcher to clear its memory.")
        return
    if choice != "SAVE":
        print("No changes.")
        return
    stamp = enrollment_stamp(path)
    profiles = load_profile(path, getpass("FaceAuth app passphrase only > "))
    try:
        if stamp != enrollment_stamp(path):
            raise ValueError("Enrollment changed during setup.")
        lid_profile.save(cache, profiles, stamp)
        print("Ready for the next watcher launch. The desktop vault is unchanged.")
    finally:
        for samples in profiles.values():
            samples.fill(0)


def verify(seconds, camera, detector, check, repeat):
    import cv2

    from faceauth.camera.camera_manager import CameraError
    from faceauth.database.connection import database_path
    from faceauth.recognition.face_encoder import FaceEncoder
    from faceauth.recognition.face_matcher import Recognition
    from faceauth.utils.config_loader import load_recognition

    if not sys.stdin.isatty():
        raise ValueError("Use an interactive terminal.")
    encoder = FaceEncoder()
    print("FaceAuth Lid Watch" if repeat else "One lid wake comparison")
    if repeat:
        print("Camera checks each lid wake until you close this window or sign out.")
        print("Minimize to keep watching. Press Ctrl+C to stop.")
    print("No recording or Windows unlock.")
    path = database_path()
    cache = path.with_name("lid-profile.dpapi")
    cached = repeat and cache.is_file()
    stamp = enrollment_stamp(path)
    if cached:
        from faceauth.database import lid_profile

        profiles = lid_profile.load(cache, stamp)
        print("Loaded Windows-protected watcher copy.")
    else:
        print("Never enter your Windows PIN or password.")
        profiles = load_profile(path, getpass("FaceAuth app passphrase > "))
    try:
        matcher = Recognition(profiles, load_recognition())

        def scan():
            matcher.reset()
            try:
                return detect(camera, detector, check, matcher=matcher, encoder=encoder)
            except (CameraError, cv2.error) as exc:
                if not repeat:
                    raise
                print(f"Camera check failed. {exc}")
                return False

        def current():
            return (not cached or cache.is_file()) and enrollment_stamp(path) == stamp

        return monitor(seconds, repeat, wait_for_lid, scan, current)
    finally:
        for samples in profiles.values():
            samples.fill(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--camera-once", action="store_true")
    modes.add_argument("--verify-once", action="store_true")
    modes.add_argument("--watch-session", action="store_true")
    modes.add_argument("--configure", action="store_true")
    parser.add_argument("--seconds", type=int, default=600)
    args = parser.parse_args()
    if sys.platform != "win32" or not 1 <= args.seconds <= 600:
        parser.error("Requires Windows and a timeout of 1 to 600 seconds.")
    if args.configure:
        from faceauth.database.connection import database_path

        try:
            configure(database_path())
            return 0
        except (ValueError, sqlite3.Error, OSError) as exc:
            print(f"Setup stopped. {exc}")
            return 4
    if args.camera_once or args.verify_once or args.watch_session:
        from faceauth.camera.camera_manager import CameraManager
        from faceauth.detection.face_detector import FaceDetector, rejection_reason
        from faceauth.utils.config_loader import load_confidence, load_settings

        detector = FaceDetector(load_confidence())
        camera = CameraManager(load_settings())
        if args.verify_once or args.watch_session:
            try:
                with single_watcher():
                    return verify(
                        args.seconds, camera, detector, rejection_reason, args.watch_session
                    )
            except KeyboardInterrupt:
                print("Watcher stopped.")
                return 130
            except (ValueError, sqlite3.Error, RuntimeError, OSError) as exc:
                print(f"Comparison stopped. {exc}")
                return 4
        print(
            "One camera check on lid wake. No recording, identification or unlock.", flush=True
        )
    result = wait_for_lid(args.seconds)
    if result:
        print("No lid wake before timeout." if result == 2 else "Subscription failed.")
        return result
    print("New lid wake detected.", flush=True)
    if args.camera_once:
        if not detect(camera, detector, rejection_reason):
            print("Camera opened. No stable usable face.")
            return 3
        print("Camera opened. Usable face detected. Windows sign-in unchanged.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
