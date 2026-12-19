"""Read-only Plasma inventory. Does not open cameras or read credentials."""

import os
import platform
import shutil
import subprocess
from pathlib import Path


def main():
    if platform.system() != "Linux":
        print("Run this check inside your Garuda Plasma desktop.")
        return 2
    print("Desktop", os.getenv("XDG_CURRENT_DESKTOP", "unknown"))
    print("Session", os.getenv("XDG_SESSION_TYPE", "unknown"))
    print("Python", platform.python_version())
    if shutil.which("pacman"):
        for name in ("plasma-workspace", "kscreenlocker", "pam"):
            result = subprocess.run(["pacman", "-Q", name], capture_output=True, text=True)
            print(result.stdout.strip() or f"{name} not found")
    for folder in ("/etc/pam.d", "/usr/lib/pam.d", "/usr/share/pam.d"):
        for path in sorted(Path(folder).glob("kde*")):
            if path.is_file():
                print("PAM file", path)
    cameras = sorted(Path("/dev").glob("video[0-9]*"))
    if not cameras:
        print("No video devices found")
    for device in cameras:
        print(device, "read/write access", os.access(device, os.R_OK | os.W_OK))
    print("Inventory only. No unlock test performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
