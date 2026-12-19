# Camera, recognition and local authentication

1. main.py checks for explicit preview intent. The OpenCV diagnostic window runs synchronously for this standalone test.
2. src/faceauth/utils/config_loader.py reads config/settings.json relative to the project. It validates the camera index and requested frame size and rate. utils/logger.py sends diagnostics to the console.
3. src/faceauth/camera/camera_manager.py owns the device. VideoCapture tries DirectShow then Media Foundation on Windows, or V4L2 on Linux, followed by automatic backend selection. A process-wide lock prevents competing modules from opening a second session. Other applications can still contend for the device.
4. tests/ uses synthetic NumPy frames and mock drivers. Hardware and OS permission checks require the manual preview.

With --detect, src/faceauth/detection verifies the model and loads YuNet before opening the webcam. The default detection confidence is 0.85 in config/settings.json. The quality check requires a single fully visible box at least 90 pixels on each side, mean grayscale intensity from 50 to 210 and Laplacian variance of at least 60. These are provisional heuristics affected by lighting, skin tone, camera noise and resolution. The preview displays inference time separately from overall frame rate.

## Recognition session

With --recognize, main.py owns the temporary profile dictionary. Each preview gets a new recognition/session.py Session. It checks face quality, calls FaceEncoder.encode on the original pixels and draws overlays last. The encoder passes five YuNet landmarks to SFace alignCrop and normalizes the resulting feature vector.

Enrollment.add spaces accepted vectors by 350 ms, rejects consecutive similarity of 0.995 or more and checks consistency with the first vector. Enrollment.commit checks the median of pairwise similarities against each existing profile for possible duplicates. Confirmation stores a matrix of 20 normalized rows by default. Canceling drops pending samples.

The matcher computes the median cosine similarity to each profile. Unknown covers both no passing profile and multiple passing profiles. A changed identity restarts the streak. Rejected frames and unknown results clear it. The preview reports a name only after the configured consecutive frame count. These checks do not prove liveness or authorize access.

## Saved mode

The --gui entry point loads ui/main_window.py. The passphrase screen opens the same database as --app. Enrollment and authentication share ui/capture_page.py because they use the same preview, camera indicator and cancellation controls. Dashboard and profile management live in ui/overview.py. History and settings have separate page modules.

CaptureWorker runs camera reads, detection, encoding and challenge processing on a QThread. Each image is copied before a Qt signal delivers it to the main thread. Only the main thread updates widgets. Authentication opens a separate SQLite connection in the worker. Enrollment returns temporary samples for explicit confirmation before writing. The UI waits for the worker to finish before allowing another scan or closing.

The --app menu validates settings and opens a per-user SQLite database. database/connection.py creates tables and enables foreign keys. database/crypto.py derives an encryption key from the app passphrase. database/repository.py owns transactions, profile access, retry state and log retention. Saving requires both capture consent and final confirmation. Disabled profiles participate in duplicate checks only.

authentication/auth_service.py checks the cooldown and loads active profiles. A fresh Session carries the structured match result separately from the preview text. After the camera closes, Repository.record checks that the same user ID is still active and commits the outcome together with retry state. main.py opens the demonstration dashboard only after a successful commit. The passphrase holder can manage profiles and see history independently of face matching.

## Head-turn challenge

Each saved-mode authentication attempt creates a new LivenessDetector. It picks left or right at random. The first stable identity with usable landmarks starts a monotonic deadline. Three centered frames establish a baseline. Three frames turned in the requested direction advance the prompt. The same identity must then face forward for the configured recognition streak, five frames by default.

An interruption resets movement progress while preserving the original deadline and identity. A different confirmed profile fails the attempt. Both the authentication service and repository require a passed gesture before recording success. Existing SQLite rows keep their original liveness status. Enrollment and temporary recognition do not run challenges.

## Packaging and evaluation

The native desktop entry point is scripts/desktop.py. It loads immutable model resources from the PyInstaller bundle and keeps settings and SQLite data in the current user's app directory. scripts/evaluate.py uses an independent, explicitly supplied study directory. It never opens the app database or camera.
