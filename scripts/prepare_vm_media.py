"""Finish only the FaceAuth-Win11 lab installer download and attach it while powered off."""

import hashlib
import os
import subprocess
import time
from pathlib import Path

VM = "FaceAuth-Win11"
BASE = Path.home() / "VirtualBox VMs"
ISO = BASE / "FaceAuth-Windows11-Evaluation.iso"
SIZE = 8225329152
URL = (
    "https://software-static.download.prss.microsoft.com/dbazure/"
    "26300.9457.260913-1737.26h2_ge_release_svc_refresh_CLIENTENTERPRISEEVAL_OEMRET_x64FRE_en-us.iso"
)


def vbox(*args: str) -> str:
    exe = Path(os.environ["ProgramFiles"]) / "Oracle/VirtualBox/VBoxManage.exe"
    return subprocess.check_output([str(exe), *args], text=True, errors="replace")


def finish() -> None:
    if not (BASE / VM / (VM + ".vbox")).is_file():
        raise RuntimeError("Missing FaceAuth-Win11 VM.")
    # Wait for an existing curl download of this specific ISO before resuming.
    check = (
        "Get-CimInstance Win32_Process -Filter \"Name='curl.exe'\" -ErrorAction Stop | "
        "Where-Object { $_.CommandLine -like '*FaceAuth-Windows11-Evaluation.iso*' } "
        "| Select-Object -ExpandProperty ProcessId"
    )
    while subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", check]).strip():
        time.sleep(30)
    if not ISO.exists() or ISO.stat().st_size < SIZE:
        subprocess.run(
            [
                "curl.exe",
                "--fail",
                "--proto",
                "=https",
                "--continue-at",
                "-",
                "--silent",
                "--show-error",
                "--retry",
                "5",
                "--output",
                str(ISO),
                URL,
            ],
            check=True,
        )
    if ISO.stat().st_size != SIZE:
        raise ValueError("Unexpected Windows installer size. No media attached.")
    with ISO.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    print("Local SHA-256", digest, flush=True)
    info = vbox("showvminfo", VM, "--machinereadable")
    if 'VMState="poweroff"' not in info or '"SATA-1-0"="none"' not in info:
        raise RuntimeError("Power off the lab VM and check its first DVD slot.")
    vbox(
        "storageattach",
        VM,
        "--storagectl",
        "SATA",
        "--port",
        "1",
        "--device",
        "0",
        "--type",
        "dvddrive",
        "--medium",
        str(ISO),
    )
    if ISO.name not in vbox("showvminfo", VM, "--machinereadable"):
        raise RuntimeError("Could not confirm the Windows ISO attachment.")
    print("Windows evaluation ISO attached. Start FaceAuth-Win11 in VirtualBox.", flush=True)


if __name__ == "__main__":
    finish()
