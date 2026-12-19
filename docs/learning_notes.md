# Phase 1 learning notes

The goal is to establish reliable input before debugging model accuracy. A virtual environment isolates OpenCV and NumPy from other projects. OpenCV returns a NumPy array whose first two dimensions are height and width. Standard color frames use blue, green, red channel order.

## Follow one frame

CameraManager.open() tries a driver and reads a test frame because an open handle alone cannot prove the device is streaming. read() returns that first frame once, then reads fresh frames. preview() draws a status strip and calls waitKey() so OpenCV processes window events. The with block calls close() even when an exception interrupts the loop.

## Interview practice

- Why validate the first frame? Some drivers can open a device but fail when streaming begins.
- How do you test unplugging a camera without hardware? Inject a fake capture object that returns a valid frame and raises an error on the next read. Check that release runs exactly once.
- Why is the requested frame rate different from measured throughput? The camera negotiates a supported mode and each processing step takes time. Measure delivered frames over elapsed time.

Suggested commit message — `feat(camera): add opt-in webcam preview, driver fallback and offline tests`

## Phase 2 — YuNet

Detection answers “Where are the faces?” Recognition will compare identity features against enrolled profiles. A high detection score says nothing about identity or liveness.

FaceDetector.detect() matches the model input to the actual frame size. Each YuNet row contains four box values, five pairs of landmark coordinates and a confidence score. rejection_reason() checks the original pixels before annotate() draws on them.

Interview questions

- Why inspect only the face region? A sharp background can hide a blurry face in a whole-frame sharpness score.
- Why reject multiple faces? Enrollment needs an unambiguous subject.
- Can a photograph pass these checks? Yes. Separate liveness checks are still needed.

Suggested commit message — `feat(detection): add verified YuNet inference and live face quality feedback`

## Phase 3 — SFace

An embedding describes a face with 128 numbers. SFace learned how to extract these features during pretraining. A fixed-class classifier predicts one of its training labels. This program instead compares a new embedding with examples in memory. Adding a user requires new examples and no retraining.

Cosine similarity measures how closely two vectors point in the same direction. For unit vectors it equals their dot product. Identical directions score 1 and perpendicular directions score 0. A score of 0.6 does not mean a 60% chance of a match.

The [OpenCV SFace tutorial](https://docs.opencv.org/4.x/d0/dd4/tutorial_dnn_face.html) lists 0.363 for pairwise cosine comparisons on LFW. We use it as an initial value in config/settings.json. Taking a median across multiple samples changes the score distribution. This system needs its own evaluation with consented same-person and different-person comparisons from separate sessions, across lighting conditions. Reserve independent data to check the chosen threshold.

Interview questions

- What causes a false acceptance? A different person scores high enough to be treated as an enrolled user. Lowering the threshold usually increases that risk.
- What causes a false rejection? A genuine user's score may drop in poor lighting or at an unfamiliar angle. Raising the threshold can reject more genuine matches.
- Why require consecutive matches? They reduce transient errors. Neighboring video frames are correlated, and a replay can also produce a consistent match.

Suggested commit message — `feat(recognition): add consent-based SFace enrollment and multi-frame matching`

## Phase 4 — SQLite and authentication

Repository.register saves one user and all encrypted sample rows in a single transaction. If any sample fails validation, SQLite rolls back the entire enrollment. Foreign keys let deletion remove related samples while keeping the attempt record with its user reference cleared. Bound SQL parameters keep names and other input separate from SQL instructions.

Authentication uses a fresh recognition streak for each attempt. The database stores a separate retry counter so clearing history cannot reset it. Configuration keeps timeout, retry and retention settings visible and adjustable without editing Python. These development defaults need evaluation.

Run the saved-mode checklist in README.md and verify persistence, cancellation and deletion. The automated two-launch test uses simulated video and an isolated database.

Interview questions

- Why encrypt each embedding instead of hashing it? Recognition compares nearby vectors. Even small differences change a cryptographic hash, while decryption restores the vectors for similarity comparison.
- Why check the user ID again before granting access? Another session may have disabled or deleted the profile during capture.
- Why track liveness separately? A matching face can come from a display or print. Phase 4 records liveness as unchecked.

Suggested commit message — `feat(auth): persist encrypted face samples and gate the demo dashboard`

## Phase 5 — Randomized head turns

YuNet provides both eyes and the nose. The function nose_offset projects the nose onto the line between the eyes and measures its position relative to the midpoint. The distance between eyes supplies a scale. If the eyes are 60 pixels apart, a movement of 12 pixels along that line changes the offset by 0.20. Moving the entire face sideways by 12 pixels leaves the relative offset unchanged.

LivenessDetector.update tracks the center, turn and return stages. A turn requires a shift of at least 0.17 eye separations from the baseline and an absolute offset of at least 0.12 in the requested direction. These are experimental thresholds. A monotonic clock measures elapsed time even if the system clock changes.

Interview questions

- Why require a return to center? A single side-facing pose cannot complete the ordered sequence.
- Why bind progress to a profile? A different recognized person must not finish someone else's challenge.
- What does a passing gesture establish? The measured landmarks followed the prompt. An RGB feed provides no independent depth measurement.

Suggested commit message — `feat(liveness): require a timed randomized head turn for demo access`

## Phase 6 — PySide6 desktop interface

The Qt event loop processes clicks, repaints and keyboard input. CaptureWorker.run handles camera and recognition tasks on another thread. Its frame signal delivers a copied image, a prompt and a sample count. Workspace.finished restores the controls after the camera is released. Workspace.save stores the profile only after confirmation.

Follow the desktop checklist in README.md. Cancel a capture and check that Profiles has no new entry. After saving, relaunch and verify the profile persists. Try verification with a stationary face, then follow a fresh challenge and compare the outcomes in History.

Interview questions

- Why copy each image? A camera buffer may be reused while the GUI still needs the previous frame.
- Why use separate SQLite connections? Each thread owns its connection and transaction lifecycle.
- Why wait for the worker before closing? It lets the capture context release the device before Qt destroys the thread.

Suggested commit message — `feat(ui): add PySide6 enrollment, verification and profile management`

## Phase 7 — Evaluation and deployment

Run scripts/evaluate.py to time YuNet, SFace and matching separately. The [report](evaluation.md) gives the input sizes and limits of the results. The function summarize evaluates accepted, rejected and ambiguous probes at several thresholds. Recognition.update batches same-sized profiles and falls back to individual comparisons for different sample counts.

The [deployment instructions](deployment.md) cover building and testing each platform. scripts/package.py verifies the model digests before packaging and runs the native executable in an isolated temporary home. Use the [interview notes](interview.md) to explain the difference between synthetic performance, identification accuracy and end-to-end authentication.

Suggested commit message — `feat(release): benchmark matching and package the desktop app`

## Lid wake and profile protection

A match while locked demonstrates camera availability and recognition.
The Windows session remained locked after the comparison. Current-user
DPAPI lets the watcher read a separate template after sign-in. This
extends trust to other processes under the same account, so saving that
copy requires explicit local consent. It cannot authenticate Windows.

## Checking whether Windows unlocked

I measured three separate facts in the Windows lab. The face matcher
can recognize an enrolled profile, the test tile can display a result,
and Windows can still report a locked session. Check both matching and
nonmatching inputs for both logon and unlock. A successful call to the
tile can return an empty credential. If the lock state changes during
capture, the watcher cannot tell who unlocked the PC and discards the
result. See the [test record and API review](windows-sign-in-assessment.md).
