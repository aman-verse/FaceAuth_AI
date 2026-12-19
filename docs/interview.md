# Résumé and interview notes

## Suggested résumé entry

**FaceAuth AI | Python, OpenCV, PySide6, SQLite**

- Built an offline desktop face authentication demo using YuNet landmarks, SFace embeddings, multi-frame cosine matching and randomized head-turn challenges.
- Implemented consent-based enrollment, encrypted biometric templates, audit history, timeout handling and camera processing on a Qt worker thread.
- Packaged and smoke-tested a Windows desktop build and developed a threshold evaluation tool for separate known and unknown samples.

## Interview practice

**Why use median similarity?** A single unusual enrollment sample has less influence on the median. This also changes the score distribution and requires calibration with representative users.

**Where is the bottleneck?** Detection and encoding accounted for most of the measured synthetic workload. Batching helps larger galleries but does little for a single profile.

**What happens after an ambiguous match?** The matcher rejects a probe when multiple profiles pass. The recognition streak resets, so a user must establish a new stable match.

**What is the security boundary?** The app gates a demonstration dashboard. Local passphrase holders can manage profiles. Names and history are readable in SQLite. An RGB gesture does not establish reliable spoof resistance.

**How would you validate a deployment?** Separate enrollment and test sessions, include unknown participants, stratify by lighting, record failures to capture, and evaluate full live attempts separately from frame matching. Report denominators and uncertainty before making accuracy claims.
