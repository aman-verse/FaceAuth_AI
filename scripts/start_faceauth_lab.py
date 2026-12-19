"""Start the offline Windows VM and attach its webcam before guest login."""

import os
import re
import subprocess
from pathlib import Path

VM = "FaceAuth-Win11"


def vbox(*args: str) -> list[str]:
    exe = Path(os.environ["ProgramFiles"]) / "Oracle/VirtualBox/VBoxManage.exe"
    return subprocess.check_output([str(exe), *args], text=True).splitlines()


def main() -> None:
    info = vbox("showvminfo", VM, "--machinereadable")
    if (
        'cableconnected1="off"' not in info
        or any(re.match(r'^nic[2-8]="(?!none")', line) for line in info)
        or 'clipboard="disabled"' not in info
    ):
        raise SystemExit("Disconnect VM networking and disable shared clipboard first.")
    cameras = [
        match[1]
        for line in vbox("list", "webcams")
        if (match := re.fullmatch(r'\s*(\.\d+)\s+"HP HD Camera"\s*', line))
    ]
    if len(cameras) != 1:
        raise SystemExit("Expected exactly one HP HD Camera.")
    camera = cameras[0]
    if 'VMState="poweroff"' in info:
        vbox("startvm", VM, "--type", "gui")
    elif 'VMState="running"' not in info:
        raise SystemExit("The VM must be powered off or running.")
    control = ("controlvm", VM, "webcam")
    if camera not in vbox(*control, "list"):
        vbox(*control, "attach", camera)
    if camera not in vbox(*control, "list"):
        raise SystemExit("Camera attachment failed.")
    print("HP HD Camera attached. Guest capture and Windows authentication remain unverified.")


if __name__ == "__main__":
    main()
