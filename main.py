import argparse
import logging
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from getpass import getpass
from pathlib import Path
from time import perf_counter

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from faceauth.authentication.auth_service import authenticate  # noqa: E402
from faceauth.camera.camera_manager import CameraError, CameraManager  # noqa: E402
from faceauth.database.connection import connect, database_path  # noqa: E402
from faceauth.database.crypto import unlock  # noqa: E402
from faceauth.database.repository import Repository  # noqa: E402
from faceauth.detection.face_detector import FaceDetector, annotate  # noqa: E402
from faceauth.recognition.face_encoder import FaceEncoder  # noqa: E402
from faceauth.recognition.face_matcher import Profiles  # noqa: E402
from faceauth.recognition.session import Session  # noqa: E402
from faceauth.services.enrollment_service import Enrollment  # noqa: E402
from faceauth.utils.config_loader import (  # noqa: E402
    load_auth,
    load_confidence,
    load_recognition,
    load_settings,
)
from faceauth.utils.logger import configure_logging  # noqa: E402

TITLE = "FaceAuth AI | Camera active | Q or Esc to exit"


def preview(
    detect: bool = False, seconds: int | None = None, session: Session | None = None
) -> bool:
    """Return True only for a completed enrollment or head-turn challenge."""
    settings = load_settings()
    detector = FaceDetector(load_confidence()) if detect or session else None
    logging.info("Starting camera %d for local preview. No recording.", settings.index)
    try:
        with CameraManager(settings) as camera:
            cv2.namedWindow(TITLE, cv2.WINDOW_NORMAL)
            started = perf_counter()
            count = 0
            outcomes: Counter[str] = Counter()
            while True:
                frame = camera.read()
                height, width = frame.shape[:2]
                if detector:
                    start = perf_counter()
                    faces = detector.detect(frame)
                    elapsed = (perf_counter() - start) * 1000
                    if session:
                        status = session.process(frame, faces)
                    else:
                        status = annotate(frame, faces)
                        outcomes[status] += 1
                        status += f"   |   YuNet {elapsed:.0f} ms"
                    cv2.rectangle(frame, (0, height - 35), (width, height), (22, 29, 37), -1)
                    text_width = cv2.getTextSize(status, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)[0][
                        0
                    ]
                    scale = 0.55 * min(1.0, max(1, width - 24) / max(1, text_width))
                    cv2.putText(
                        frame,
                        status,
                        (12, height - 12),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        scale,
                        (255, 255, 255),
                        1,
                        cv2.LINE_AA,
                    )
                cv2.rectangle(frame, (0, 0), (width, 36), (22, 29, 37), -1)
                cv2.circle(frame, (17, 18), 6, (104, 221, 82), -1)
                cv2.putText(
                    frame,
                    f"CAMERA ACTIVE   {width} x {height}   Q to stop",
                    (32, 24),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (255, 255, 255),
                    1,
                    cv2.LINE_AA,
                )
                cv2.imshow(TITLE, frame)
                count += 1
                if seconds and perf_counter() - started >= seconds:
                    if session:
                        session.timed_out = True
                    break
                if cv2.waitKey(10) & 0xFF in (27, ord("q"), ord("Q")):
                    break
                if cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1:
                    break
                if session and session.enrollment and session.enrollment.complete:
                    return True
                if session and session.liveness:
                    if session.liveness.status in ("failed", "timeout"):
                        break
                    if session.liveness.status == "passed":
                        return True
            logging.info("Preview %.1f FPS", count / (perf_counter() - started))
            for label, total in outcomes.most_common():
                logging.info("%s — %d of %d frames", label, total, count)
    finally:
        cv2.destroyAllWindows()
        logging.info("Preview ended.")
    return False


def enroll(
    encoder: FaceEncoder,
    profiles: Profiles,
    seconds: int | None,
    repository: Repository | None = None,
) -> None:
    settings = load_recognition()
    name = input("Profile name (1-24 ASCII letters, digits or underscores) > ").strip()
    if not (name.isascii() and name.replace("_", "a").isalnum() and len(name) <= 24):
        print("Invalid name.")
        return
    if name.casefold() in {"unknown", "checking", *(key.casefold() for key in profiles)}:
        print("Choose a unique, non-reserved name.")
        return
    print("Only you should be in view. Vary your angle slightly. Q cancels.")
    if repository:
        print("SAVE stores encrypted face features locally until deletion.")
        print("Your name and attempt history are readable in the local database.")
    else:
        print("The camera will capture face features in memory until deletion or exit.")
    if input("Type YES to consent and start enrollment > ").strip() != "YES":
        return
    pending = Enrollment(settings)
    session = Session(encoder, profiles, settings, pending)
    if not preview(seconds=seconds, session=session):
        print("Enrollment canceled. Samples discarded.")
        return
    where = "on this device" if repository else "for this session"
    if input(f"Type SAVE to keep {name} {where} > ").strip() == "SAVE":
        pending.commit(name, profiles)
        if repository:
            repository.register(name, profiles[name])
            print("Profile saved. Choose A to test authentication.")
        else:
            print("Enrolled. Choose R to test recognition.")
    else:
        print("Samples discarded.")


def recognition_menu(seconds: int | None) -> None:
    encoder = FaceEncoder()
    profiles: Profiles = {}
    print("Local recognition demo. Closing clears profiles. No liveness or access control.")
    print("Only consenting people should appear on camera. Q closes a preview.")
    while True:
        print("Temporary profiles", ", ".join(profiles) or "(none)")
        action = input("[E]nroll  [R]ecognize on camera  [D]elete  [Q]uit > ").strip().lower()
        try:
            if action == "q":
                return
            if action == "e":
                enroll(encoder, profiles, seconds)
            elif action == "r":
                if not profiles:
                    print("Enroll a profile first.")
                    continue
                preview(seconds=seconds, session=Session(encoder, profiles, load_recognition()))
            elif action == "d":
                name = input("Exact name to delete > ").strip()
                if name in profiles and input("Type DELETE to confirm > ").strip() == "DELETE":
                    del profiles[name]
                    print("Profile removed.")
        except (CameraError, ValueError, cv2.error, OSError) as exc:
            logging.error("%s", exc)


def dashboard(repo: Repository) -> None:
    print("\nFaceAuth AI | Demo dashboard | Head turn passed")
    print(f"{len(repo.users())} profiles | Camera released")
    show_history(repo, 5)
    input("Press Enter to lock the dashboard > ")


def show_history(repo: Repository, limit: int = 20) -> None:
    rows = repo.history(limit)
    counts = dict(
        repo.db.execute(
            "SELECT authentication_status,COUNT(*) FROM authentication_logs "
            "GROUP BY authentication_status"
        )
    )
    print(
        f"Retained attempts | {counts.get('success', 0)} passed | "
        f"{counts.get('failure', 0)} failed"
    )
    for row in rows:
        print(
            row["timestamp"],
            "UTC",
            row["username"] or "-",
            row["authentication_status"],
            f"liveness={row['liveness_status']}",
            row["failure_reason"] or "",
        )


def app_menu(repo: Repository, seconds: int | None) -> None:
    print("Demo only. Follow the head-turn prompt. Replays may still match.")
    print("A starts the camera. Only consenting people should be in view.")
    print("Attempt history is stored locally for", repo.settings.log_retention_days, "days.")
    while True:
        print("\n[E]nroll  [A]uthenticate  [U]sers  [T]oggle active  [D]elete profile")
        action = input("[H]istory  [C]lear history  [Q]uit > ").strip().lower()
        try:
            if action == "q":
                return
            if action == "e":
                enroll(FaceEncoder(), repo.profiles(include_disabled=True), seconds, repo)
            elif action == "a":
                success, message = authenticate(repo, FaceEncoder(), preview, seconds)
                print(message)
                if success:
                    dashboard(repo)
            elif action == "u":
                for row in repo.users():
                    print(
                        row["username"],
                        row["created_at"],
                        "UTC",
                        "active" if row["is_active"] else "disabled",
                    )
            elif action in ("t", "d"):
                name = input("Exact profile name > ").strip()
                user = next((row for row in repo.users() if row["username"] == name), None)
                if not user:
                    print("Profile not found.")
                elif action == "t":
                    repo.set_active(name, not user["is_active"])
                    print("Disabled." if user["is_active"] else "Enabled.")
                elif input("Type DELETE to remove profile and samples > ") == "DELETE":
                    repo.delete(name)
                    print("Profile removed. Previous events are unlinked.")
            elif action == "h":
                show_history(repo)
            elif action == "c" and input("Type CLEAR to delete all history > ") == "CLEAR":
                repo.clear_history()
                print("History deleted.")
        except (CameraError, ValueError, cv2.error, OSError) as exc:
            logging.error("%s", exc)


def persistent_app(seconds: int | None) -> None:
    settings = load_auth()
    load_confidence()
    load_recognition()
    load_settings()
    if not sys.stdin.isatty():
        raise ValueError("Use an interactive terminal for private passphrase entry.")
    with closing(connect(database_path())) as db:
        if db.execute("SELECT 1 FROM vault").fetchone():
            secret = getpass("FaceAuth app passphrase > ")
        else:
            print("Create a separate app passphrase (12+ characters). No recovery.")
            print("Do not use your Windows PIN or password.")
            secret = getpass("New passphrase > ")
            if secret != getpass("Repeat passphrase > "):
                raise ValueError("Passphrases did not match.")
        cipher = unlock(db, secret)
        del secret
        app_menu(Repository(db, cipher, settings), seconds)


def main() -> int:
    parser = argparse.ArgumentParser(description="FaceAuth AI local face recognition")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--gui", action="store_true", help="Open the FaceAuth desktop app.")
    modes.add_argument(
        "--app", action="store_true", help="Open local saved profiles and demo authentication."
    )
    modes.add_argument(
        "--recognize",
        action="store_true",
        help="Open the temporary enrollment and recognition menu.",
    )
    modes.add_argument(
        "--detect",
        action="store_true",
        help="Turn on the webcam for offline YuNet face detection.",
    )
    modes.add_argument(
        "--camera-test",
        action="store_true",
        help="Turn on the webcam for a live preview without recording.",
    )
    parser.add_argument(
        "--seconds", type=int, help="Stop automatically after this many seconds."
    )
    args = parser.parse_args()
    if args.seconds is not None and args.seconds < 1:
        parser.error("--seconds must be positive")
    if args.gui and args.seconds is not None:
        parser.error("--seconds is for terminal previews only.")
    if not (args.camera_test or args.detect or args.recognize or args.app or args.gui):
        parser.print_help()
        return 0
    configure_logging()
    try:
        if args.gui:
            from faceauth.ui.main_window import run

            return run()
        if args.app:
            persistent_app(args.seconds)
        elif args.recognize:
            recognition_menu(args.seconds)
        else:
            preview(args.detect, args.seconds)
    except (CameraError, ValueError, cv2.error, OSError, sqlite3.Error) as exc:
        logging.error("%s", exc)
        return 1
    except (EOFError, KeyboardInterrupt):
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
