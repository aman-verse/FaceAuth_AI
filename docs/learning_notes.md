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
