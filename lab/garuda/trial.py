"""Temporary enrollment and a fresh Linux camera check, independent of PAM."""

import os
import sys
import tempfile
from pathlib import Path


def trial(scan):
    with tempfile.TemporaryDirectory(prefix="faceauth-", dir="/dev/shm") as folder:
        profile = Path(folder) / "trial.npy"
        print("Look at the webcam for 20 samples.")
        if not scan(True, profile):
            print("Enrollment failed. Close camera apps and check lighting and /dev/video0.")
            return 1
        input("Enrollment complete. Press Enter to test a fresh scan.")
        if not scan(False, profile):
            print("No match. KDE settings are unchanged.")
            return 1
        print("FACE MATCH PASSED. This tests recognition only. KDE unlock is unchanged.")
        return 0


if __name__ == "__main__":
    if sys.platform != "linux" or os.geteuid() == 0:
        sys.exit("Run as your regular Linux desktop user without sudo.")
    if not Path("/dev/shm").is_dir():
        sys.exit("No temporary memory filesystem available.")
    from face import scan

    try:
        sys.exit(trial(scan))
    except (KeyboardInterrupt, EOFError):
        sys.exit("Test stopped.")
