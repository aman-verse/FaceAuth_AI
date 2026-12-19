# Local deployment

## Windows x64

Use the existing folder `dist/FaceAuth-Windows-AMD64` or extract the complete ZIP of the same name. Open **FaceAuth.exe**. It needs the adjacent _internal folder containing Qt, Python, OpenCV and both models. The executable is unsigned. Check your build and its checksum before using a copied archive.

```powershell
Get-FileHash .\dist\FaceAuth-Windows-AMD64.zip -Algorithm SHA256
Get-Content .\dist\FaceAuth-Windows-AMD64.zip.sha256
```

The first hash should match the hash recorded beside the original archive. A checksum helps detect copying errors. It does not establish who built the program. Keep your passphrase separate from Windows credentials.

The source and packaged apps share the same per-user profile database. The executable seeds its own settings.json beside that database on first use. Later settings changes in the source checkout do not change the packaged copy. No startup tasks, services or OS login components are installed.

## Linux source package

The Linux tarball includes source, tests and verified weights. It needs Python 3.11 or 3.12 with venv, a desktop session, Qt/OpenGL runtime libraries and internet access for the initial pip installation. Extract in a new writable directory. From the folder containing the tarball run these commands.

```sh
sha256sum -c FaceAuth-Linux-source.tar.gz.sha256
tar -xzf FaceAuth-Linux-source.tar.gz
cd FaceAuth
sh scripts/linux.sh
```

After setup the launcher reuses the local virtual environment. If the initial download fails, restore network access and run it again. Linux execution and native Linux builds need verification on a Linux host. The Windows executable is specific to Windows.

## Rebuild from source

Use the project virtual environment. Move any previous native build folder to a separate location before rebuilding. The script refuses to overwrite an existing native folder.

```powershell
.\.venv\Scripts\python -m pip install -r requirements-build.txt
.\.venv\Scripts\python scripts/download_models.py
.\.venv\Scripts\python scripts/package.py
.\.venv\Scripts\python scripts/package.py --linux-source
```

To build a native Linux archive on Linux, use `.venv/bin/python` with the same first three commands. The native builder uses PyInstaller in directory mode and runs a camera-free self-test in a temporary home. It checks the GUI, encrypted in-memory SQLite storage, ONNX inference and illustration before packaging. A new archive and SHA-256 file appear under dist. The program is a local project build. Review third-party terms and distribution requirements before publishing a binary.

## Manual validation

Open the application without a network connection. Verify that the camera stays off until requested. With consent, enroll a test alias, explicitly save it, close the app, reopen and authenticate. Check the head-turn prompt, cancellation and history. Remove the test profile and clear test logs only if you intend to erase all retained events.
