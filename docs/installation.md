# Setup

Use Python 3.11 or 3.12 and a graphical desktop. Start in the repository root. The first two commands on each platform are for fresh installations. The final command activates the camera.

## Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python scripts/download_models.py
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\ruff check .
.\.venv\Scripts\python main.py --camera-test
```

## Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/download_models.py
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
.venv/bin/python main.py --camera-test
```

## Troubleshooting

- If the turn prompt disappears, move more slowly and turn only a little. Keep both eyes in view. The preview assumes a standard unmirrored camera. Your left appears on the right side of the image. If the camera driver mirrors the feed, disable mirroring in its settings.
- If the time limit is too short, adjust `liveness.timeout_seconds` in config/settings.json and restart. It must be a positive integer no greater than `authentication.timeout_seconds`. The overall scan can end sooner if you use `--seconds`.

- Upgrading from Phase 3 requires the updated requirements file. Run `.\.venv\Scripts\python -m pip install -r requirements.txt` on Windows or `.venv/bin/python -m pip install -r requirements.txt` on Linux. This installs cryptography for encrypted profile storage.
- Start `main.py --app` from an interactive terminal. Passphrase input is hidden. An incorrect passphrase or damaged data prevents decryption. Check your keyboard layout and try again. There is no recovery key.
- The default cooldown lasts 30 seconds after five failed scans. Cancellations and camera errors count. Clearing event history leaves the cooldown intact.

- If recognition reports a missing or invalid model, rerun the download command above with internet access. The previews work offline after verification.
- If enrollment stalls, keep one well-lit face in frame and make small changes in angle. Samples must be at least 350 ms apart. Near-duplicates and samples unlike the first face are skipped. Run without a time limit during enrollment.
- If a name never appears, watch for quality warnings or a resetting match count. Repeat enrollment in even light. The similarity threshold is experimental. Lowering it can increase false matches.

- If imports fail, select the project virtual environment in VS Code and use its Python executable.
- If the device cannot open, close video meeting apps, open the privacy shutter and try index 1 in config/settings.json. Windows users should check Settings > Privacy & security > Camera and desktop app access. Linux users should check permissions on the selected /dev/video device.
- If the displayed resolution differs from settings, the driver may have selected another mode. Try 640 by 480 at 30 FPS.
- If the stream stops, reconnect the device and restart the test. Use a desktop session with the GUI-enabled OpenCV package for preview.
