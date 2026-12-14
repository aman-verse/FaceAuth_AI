# FaceAuth AI

Phase 5 requires a randomized head turn before opening the terminal demo dashboard. OpenCV YuNet detects faces and tracks landmarks while SFace compares identities offline. This basic RGB check can still be fooled by replays or manipulated images. Windows sign-in and startup are unchanged.

## Saved profiles and demo authentication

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

- [Setup, tests and troubleshooting](docs/installation.md)
- [Camera architecture](docs/architecture.md)
- [Learning notes and interview questions](docs/learning_notes.md)
