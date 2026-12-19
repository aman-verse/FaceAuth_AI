"""Build native desktop releases or a portable Linux source bundle."""

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tarfile
from importlib.metadata import distribution
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "src"))
from faceauth.detection import model as yunet  # noqa: E402
from faceauth.recognition import model as sface  # noqa: E402


def smoke(executable: Path) -> None:
    """Use a temporary home and no real database, camera or biometric inputs."""
    with TemporaryDirectory(dir=ROOT / "build") as home:
        env = dict(os.environ, LOCALAPPDATA=home, HOME=home, QT_QPA_PLATFORM="offscreen")
        subprocess.run([executable, "--self-test"], check=True, timeout=90, cwd=home, env=env)


def native() -> Path:
    target = f"FaceAuth-{platform.system()}-{platform.machine()}"
    folder = DIST / target
    if folder.exists():
        raise FileExistsError(f"Move the previous release first: {folder}")
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onedir",
        "--windowed",
        "--noupx",
        "--log-level",
        "WARN",
        "--name",
        "FaceAuth",
        "--paths",
        "src",
        "--specpath",
        "build",
        "--workpath",
        str(ROOT / "build" / "work"),
    ]
    assets = [
        (ROOT / "config/settings.json", "config"),
        (ROOT / "src/faceauth/ui/scan.svg", "faceauth/ui"),
        (yunet.MODEL, "models"),
        (sface.MODEL, "models"),
    ]
    for path, destination in assets:
        args.extend(["--add-data", f"{path}:{destination}"])
    with TemporaryDirectory(dir=ROOT / "build") as staging:
        args.extend(["--distpath", staging])
        subprocess.run([*args, "scripts/desktop.py"], cwd=ROOT, check=True)
        built = Path(staging) / "FaceAuth"
        executable = "FaceAuth.exe" if os.name == "nt" else "FaceAuth"
        smoke(built / executable)
        built.rename(folder)
    return bundle(folder, executable)


def bundle(folder: Path, executable: str) -> Path:
    notices = folder / "licenses"
    notices.mkdir(exist_ok=True)
    for src in [*(ROOT / "models").glob("*-LICENSE.txt"), *(ROOT / "docs").glob("Qt-*.txt")]:
        shutil.copyfile(src, notices / src.name)
    for package in [
        "opencv-python",
        "numpy",
        "cryptography",
        "PySide6-Essentials",
        "shiboken6",
        "cffi",
    ]:
        for item in distribution(package).files or ():
            if ".dist-info" in str(item) and "license" in item.name.lower():
                shutil.copyfile(item.locate(), notices / f"{package}-{item.name}")
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.is_file():
        shutil.copyfile(python_license, notices / "Python.txt")
    shutil.copyfile(ROOT / "docs/privacy.md", folder / "Privacy.md")
    (folder / "Start here.txt").write_text(
        f"Extract the entire folder and launch {executable}. Keep _internal beside it.\n"
        "Use your FaceAuth passphrase. New users should choose a separate passphrase.\n"
        "Enrollment > Start capture > Save profile. Authenticate > Start verification.\n"
        "Demo only. This does not unlock your operating system. See Privacy.md.\n",
        encoding="utf-8",
    )
    smoke(folder / executable)
    kind = "zip" if os.name == "nt" else "gztar"
    return Path(shutil.make_archive(str(folder), kind, root_dir=DIST, base_dir=folder.name))


def linux_source() -> Path:
    """Assemble a source distribution without copying local state or Windows binaries."""
    archive = DIST / "FaceAuth-Linux-source.tar.gz"
    paths = [
        ROOT / p
        for p in (
            "main.py",
            "requirements.txt",
            "requirements-dev.txt",
            "requirements-build.txt",
            "pyproject.toml",
            "config/settings.json",
            "README.md",
            "models/README.md",
            "scripts/linux.sh",
            "scripts/desktop.py",
            "scripts/package.py",
            "scripts/download_models.py",
            "scripts/evaluate.py",
        )
    ]
    paths.extend([yunet.MODEL, sface.MODEL])
    for base, pattern in (
        ("src", "*.py"),
        ("src", "*.svg"),
        ("tests", "*.py"),
        ("models", "*-LICENSE.txt"),
        ("docs", "Qt-*.txt"),
        ("docs", "*.md"),
    ):
        paths.extend((ROOT / base).rglob(pattern))
    with tarfile.open(archive, "w:gz") as tar:
        for path in paths:
            member = tar.gettarinfo(
                str(path), arcname="FaceAuth/" + path.relative_to(ROOT).as_posix()
            )
            member.uid = member.gid = 0
            member.uname = member.gname = ""
            member.mode = 0o755 if path.suffix == ".sh" else 0o644
            if not member.isfile() or path.is_symlink():
                raise ValueError("Package input must be a regular file.")
            if path.suffix == ".sh":
                from io import BytesIO

                body = path.read_bytes().replace(b"\r\n", b"\n")
                member.size = len(body)
                tar.addfile(member, BytesIO(body))
            else:
                with path.open("rb") as stream:
                    tar.addfile(member, stream)
    return archive


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--linux-source", action="store_true")
    args = parser.parse_args()
    for model in (yunet, sface):
        model.verify(model.MODEL.read_bytes())
    DIST.mkdir(exist_ok=True)
    (ROOT / "build").mkdir(exist_ok=True)
    archive = linux_source() if args.linux_source else native()
    checksum(archive)


def checksum(archive: Path) -> None:
    with archive.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    Path(str(archive) + ".sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    print(archive.name, digest)


if __name__ == "__main__":
    main()
