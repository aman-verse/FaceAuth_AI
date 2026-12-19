# FaceAuth AI

FaceAuth AI is an offline desktop demo built with PySide6, OpenCV YuNet and SFace. By default, a face match and randomized head turn open the demo dashboard. This basic RGB check can still be fooled by replays or manipulated images. FaceAuth does not unlock Windows.

## Garuda KDE Plasma camera trial

[Download the Garuda archive](https://github.com/aman-verse/FaceAuth_AI/raw/refs/heads/main/packages/FaceAuth-Garuda.tar.gz)
to Downloads. It includes both public OpenCV models and their licenses.
With `python-opencv` and `python-numpy` installed, run these commands in Konsole
as your normal desktop user.

```bash
cd ~/Downloads
echo '9551a09b62487fc89e49e118a244d16b12d2a78ea9742fd9835cb0ebceedbd97  FaceAuth-Garuda.tar.gz' | sha256sum -c - &&
tar -xzf FaceAuth-Garuda.tar.gz &&
bash FaceAuth-Garuda/lab/garuda/test.sh
```

The trial checks the desktop and camera, enrolls 20 samples temporarily,
then tests a fresh scan. Normal exit removes the temporary template.
It leaves KDE authentication unchanged. The separate
[Ubuntu Xfce experiment](lab/ubuntu/README.md) tested screen unlock in
a disposable VM. An RGB webcam can accept a photograph.

## HP lid watcher on Windows

**Windows unlock remains unsupported.** On the HP laptop, recognition
worked while Windows stayed locked. The [Windows assessment](docs/windows-sign-in-assessment.md)
explains why the face match cannot sign in to this account. The
[read-only status check](lab/README.md#windows-face-status-without-a-scan)
reports camera capabilities and Windows face enrollment without capturing images.

Run `scripts/WatchLid.cmd` after signing into Windows. The watcher checks one active profile on Modern Standby lid wakes. It has no liveness challenge and grants no access. Close its window to stop. Remove the optional per-user startup shortcut with `scripts/DisableLidStartup.cmd`.

By default, enter the app passphrase once per watcher session. To skip that prompt, review [the privacy tradeoff](docs/privacy.md) and run `scripts/ConfigureLid.cmd`. Choose `SAVE` to create a separate protected template or `REMOVE` to delete it. Restart the watcher after setup. See the [Windows test results](docs/windows-sign-in-assessment.md).

## Desktop quick start

**Windows package** — If you have the local build, open `dist/FaceAuth-Windows-AMD64/FaceAuth.exe`. Keep the adjacent `_internal` folder. For the Linux source bundle, run `sh scripts/linux.sh` from the extracted FaceAuth folder. See [deployment](docs/deployment.md) to build either package.

After [setup](docs/installation.md), double-click **FaceAuth AI.cmd** on Windows. From PowerShell use `.\.venv\Scripts\python main.py --gui`. On Linux run `.venv/bin/python main.py --gui`.

1. Open the workspace with your existing app passphrase. On first use, create a separate passphrase of at least 12 characters. There is no recovery key.
2. For a new profile, open **Enrollment**, enter an alias and read the consent notice. With only yourself in view, check the box and select **Start capture**. Slowly change your angle in even light.
3. After 20 good samples the camera stops. Choose **Save profile** or **Discard samples**. Look for **Enrollment successful** and verify your alias is active in **Profiles**. Existing profiles work without re-enrollment.
4. Open **Authenticate** and select **Start verification**. Face forward, follow the head-turn instruction and return to center. Success opens **Dashboard**. Camera availability reflects the most recent scan.
5. In **History**, filter by result or search by alias, UTC date or reason. **Export CSV** saves visible rows in plain text. **Clear history** removes all events after confirmation. **Profiles** supports disabling, enabling and deleting profiles.
6. **Settings** updates `config/settings.json` when running from source. The packaged executable saves separate per-user preferences. Use **Lock app** to return to passphrase entry. Minimizing during a scan cancels it.

The camera stays off until you request capture or verification. The passphrase holder can manage profiles, settings and history. Face verification protects the demonstration dashboard only. Read the [privacy notes](docs/privacy.md) before enrollment.

## Terminal alternative for saved profiles

After [setup](docs/installation.md), open an interactive PowerShell terminal in the project folder.

```powershell
.\.venv\Scripts\python main.py --app
```

On Linux run `.venv/bin/python main.py --app`. Starting the app leaves the camera off.

1. Create a unique app passphrase of at least 12 characters. Keep it safe. There is no recovery option. Never enter your Windows password or PIN.
2. Choose **E**, give an alias and type **YES** to consent. Stay alone in view, face the light and slowly vary your angle. After 20 accepted samples, type **SAVE** in the terminal. Cancel with **Q** before completion or decline saving.
3. Choose **Q** at the menu. Restart with the same command and passphrase. Choose **U** to verify the saved profile.
4. Choose **A** to start the camera. Look straight ahead until the prompt appears at the bottom of the preview. Turn your head slightly toward **your own left or right** as requested. Hold until the prompt changes, then face the camera again. The dashboard opens after a stable match and a completed gesture. Press Enter to lock it again. Press **Q** during a preview to cancel.
5. Choose **H** to see up to 20 recent attempts or **C** then **CLEAR** to erase history. **T** toggles profile activity. **D** followed by the exact alias and **DELETE** removes a profile and its embeddings. Quit with **Q** when finished.

The app encrypts saved embeddings. Names and history remain readable in the database. Read the [privacy and storage notes](docs/privacy.md) before enrolling.

For a stationary demo, select **Authenticate > Face only (demo) > Start verification**. Hold still in even light. A photo may pass. History shows **Face only**. Restarting restores the head-turn default.

### Test the head-turn check

Existing saved profiles work without re-enrollment. Select **A** and stay facing forward through the turn prompt. The dashboard should stay locked and the challenge should time out after 15 seconds. Select **A** again and follow the new prompt. Look for **Head turn passed** on the dashboard. Check **H** for the outcome of each attempt. The entire scan has a 30-second limit, including time spent finding a match.

## Temporary recognition without a database

After [setup](docs/installation.md), run this in PowerShell from the project root.

```powershell
.\.venv\Scripts\python main.py --recognize
```

On Linux use `.venv/bin/python main.py --recognize`. The menu starts with the camera off.

1. Enter **E** and a short profile name. Keep everyone else out of view. Type **YES** only if you consent to the camera collecting your face features for this session.
2. Look straight ahead, then make small natural turns in even light. The preview counts 20 usable samples. Press **Q** to cancel or let capture finish. Return to the terminal and type **SAVE** to keep the profile in memory.
3. Enter **R** to start a separate recognition preview. After five consecutive matches you should see your name and a cosine score. The percentage by the box describes face detection only. The green outline means usable image quality.
4. Move out of view and return. The count should restart. An unenrolled volunteer who expressly agrees to the test can try alone and should see **Unknown**. Never use this result to grant access.
5. Press **Q** in the preview to return to the terminal. Enter **D**, the exact profile name and **DELETE** to remove it. Enter **Q** at the menu to end the program and discard all profiles.

In this mode profiles exist only for this run. The terminal shows profile names. No photos or embeddings are saved.

## Camera diagnostics

```powershell
.\.venv\Scripts\python main.py --detect --seconds 10
```

For a fresh installation, [download the models](models/README.md) first. On Linux run `.venv/bin/python main.py --detect --seconds 10`. Use `--camera-test` in place of `--detect` for plain video. Omit `--seconds 10` for an unlimited preview.

Center your face in even light. Look for a green box, five landmarks and a detection score. Move out of view to test the no-face message. Amber boxes indicate a quality issue or multiple faces. Press Q or Esc to stop early. Check the terminal for frame counts by outcome. If focus warnings persist, clean the lens and hold still. For lighting warnings, face a light source and avoid bright windows behind you.

Running main.py without arguments prints help and leaves the camera off. Camera diagnostics keep frames in memory and write no authentication history.

## Windows sign-in

[Startup applications](https://support.microsoft.com/en-us/windows/experience/startup-boot/configure-startup-applications-in-windows) run at user sign-in. For native face unlock, see [Windows Hello](https://support.microsoft.com/en-us/windows/security/configure-windows-hello) and check Settings > Accounts > Sign-in options > Facial recognition. This requires compatible infrared hardware.

## Developer guide

- [Performance results, evaluation protocol and limitations](docs/evaluation.md)
- [Build packages and verify checksums](docs/deployment.md)
- [Résumé and interview preparation](docs/interview.md)

- [Setup, tests and troubleshooting](docs/installation.md)
- [Camera architecture](docs/architecture.md)
- [Learning notes and interview questions](docs/learning_notes.md)
