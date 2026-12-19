# FaceAuth AI evaluation report

## Scope and data

The timing run used Windows 11 x64, Python 3.12.10, OpenCV 4.12.0 with 12 OpenCV threads, and NumPy 2.2.6. The benchmark reused eight seeded 640 × 480 noise images. It performed five warm-up iterations followed by 150 timed iterations. SFace used fixed synthetic landmarks independently of YuNet's detections. The gallery contained one synthetic profile with 20 copies of the same vector.

**Consented real-person dataset size for this evaluation is zero.** Recognition accuracy, FAR, FRR, score distributions on real faces, lighting robustness and presentation attack resistance remain unmeasured. The existing 0.363 threshold remains provisional. The tests exercise metric arithmetic with synthetic scores and check that ambiguous results are rejected.

## Measured processing times

| Stage | Mean (ms) | Median (ms) | 95th percentile (ms) |
| --- | ---: | ---: | ---: |
| YuNet detection | 16.357 | 16.854 | 18.314 |
| SFace alignment and embedding | 13.639 | 14.085 | 16.195 |
| Profile comparison and streak update | 0.148 | 0.143 | 0.175 |

Combined throughput was **33.17 iterations per second**. This excludes device capture, quality gating, liveness, display, storage and model startup. It cannot predict live preview FPS or time to unlock. Reproduce from the project root with `.\.venv\Scripts\python scripts/evaluate.py --iterations 150`. On Linux use `.venv/bin/python`.

## Matcher optimization

A separate matching-only timing test used a seeded 20 × 128 matrix of normalized float32 vectors repeated across profiles. Each time is the best average across three runs of 500 consecutive updates. Initialization was outside the timed loop. Repeating the same gallery is useful for timing but tells us nothing about recognition quality.

| Profiles | Original ms/update | Batched ms/update |
| ---: | ---: | ---: |
| 1 | 0.0349 | 0.0356 |
| 10 | 0.2491 | 0.0448 |
| 100 | 2.2802 | 0.0707 |

The batch path compares equal-length profiles together. Its additional array uses approximately 1 MiB for 100 profiles of 20 vectors. Unequal sample counts and single profiles retain the original path. Tests compare both decisions and similarity scores against the reference implementation.

## How to evaluate real faces

Use a private, unsynced directory and obtain informed consent for this evaluation from everyone pictured. Keep the existing app gallery and personal database separate. Use stable, case-insensitive aliases. Capture enrollment and probe images in different sessions. Include people absent from the gallery to measure false accepts. Do not reuse enrollment frames.

```text
study/
  gallery/
    person01/   (15–30 distinct reference images)
    person02/
  probes/
    normal/
      person01/
      visitor01/
    dim/
      person02/
      visitor02/
    bright/
      person01/
    backlit/
      visitor01/
```

Supported files are JPG, JPEG and PNG. The four lighting labels are optional groups. Each reference must contain exactly one usable face. The evaluator checks for exact duplicate decoded images and rejects invalid reference images. Use comparable numbers of known and unknown probes under each condition. Review who appears in each split before running.

```powershell
.\.venv\Scripts\python scripts/evaluate.py --dataset "D:\private\study" --consent
```

The script prints aggregate JSON. It saves no images, aliases, individual scores or embeddings. It reports overall and lighting-specific counts, detector and encoder timing, genuine and impostor cosine summaries, and a threshold sweep including the configured threshold. Compare rates with their denominators. A null rate means no eligible probes.

- FAR is the fraction of unknown probes assigned a single enrolled identity.
- FRR here is the fraction of known probes that fail to return the correct identity. The wrong_identity count identifies misidentifications within that total.
- A quality rejection yields no prediction and remains in the denominator. Rejected frames contribute no similarity scores. Genuine distributions use the matching alias and impostor distributions use every other alias.
- Each probe is a single-frame, open-set identification trial. Full app authentication additionally requires a stable streak and timed head turn. Measure that workflow separately with consented live attempts.
- Select a threshold on development data and report final performance on independently held-out sessions. Do not tune against the final test set. Avoid treating correlated video frames as independent participants.
