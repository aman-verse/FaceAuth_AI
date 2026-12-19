"""Offline timing and optional, explicitly consented single-frame evaluation."""

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from faceauth.detection.face_detector import Face, FaceDetector, rejection_reason  # noqa: E402
from faceauth.recognition.face_encoder import FaceEncoder  # noqa: E402
from faceauth.recognition.face_matcher import Recognition  # noqa: E402
from faceauth.utils.config_loader import load_confidence, load_recognition  # noqa: E402


def distribution(values: list[float]) -> dict:
    if not values:
        return {"n": 0}
    quantiles = np.percentile(values, [5, 50, 95])
    return {
        "n": len(values),
        "mean": round(float(np.mean(values)), 5),
        "p05": round(float(quantiles[0]), 5),
        "median": round(float(quantiles[1]), 5),
        "p95": round(float(quantiles[2]), 5),
    }


def benchmark(detector: FaceDetector, encoder: FaceEncoder, iterations: int) -> dict:
    """Time the actual models on synthetic pixels and fixed alignment points."""
    rng = np.random.default_rng(7)
    frames = rng.integers(0, 256, (8, 480, 640, 3), dtype=np.uint8)
    face = Face(
        (240, 130, 160, 200), ((282, 198), (358, 198), (320, 238), (294, 280), (346, 280)), 1
    )
    vector = encoder.encode(frames[0], face)
    matcher = Recognition({"demo": np.stack([vector] * 20)}, load_recognition())
    detect, encode, compare = [], [], []
    for i in range(-5, iterations):
        image = frames[i % len(frames)]
        start = perf_counter()
        detector.detect(image)
        mid = perf_counter()
        feature = encoder.encode(image, face)
        end = perf_counter()
        matcher.update(feature)
        done = perf_counter()
        if i >= 0:
            detect.append((mid - start) * 1000)
            encode.append((end - mid) * 1000)
            compare.append((done - end) * 1000)
    return {
        "input": "synthetic noise, 640x480, fixed landmarks, one 20-vector profile",
        "warmup": 5,
        "opencv": cv2.__version__,
        "opencv_threads": cv2.getNumThreads(),
        "detection_ms": distribution(detect),
        "alignment_embedding_ms": distribution(encode),
        "match_ms": distribution(compare),
        "compute_fps": round(1000 * iterations / (sum(detect) + sum(encode) + sum(compare)), 2),
    }


def summarize(
    names: list[str], attempts: list[tuple[str, np.ndarray | None]], thresholds: list[float]
) -> dict:
    """Use open-set decisions. An ambiguous match counts as rejection."""
    genuine, impostor = [], []
    known = sum(alias in names for alias, _ in attempts)
    unknown = len(attempts) - known
    for alias, scores in attempts:
        if scores is None:
            continue
        for name, score in zip(names, scores, strict=True):
            (genuine if name == alias else impostor).append(float(score))
    sweep = []
    for threshold in thresholds:
        false_accepts = false_rejects = misidentified = 0
        for alias, scores in attempts:
            passing = [] if scores is None else np.flatnonzero(scores >= threshold)
            predicted = names[passing[0]] if len(passing) == 1 else None
            if alias in names:
                false_rejects += predicted != alias
                misidentified += predicted is not None and predicted != alias
            else:
                false_accepts += predicted is not None
        sweep.append(
            {
                "threshold": threshold,
                "false_accepts": false_accepts,
                "false_rejects": false_rejects,
                "wrong_identity": misidentified,
                "FAR": false_accepts / unknown if unknown else None,
                "FRR": false_rejects / known if known else None,
            }
        )
    return {
        "known": known,
        "unknown": unknown,
        "quality_rejected": sum(scores is None for _, scores in attempts),
        "genuine": distribution(genuine),
        "impostor": distribution(impostor),
        "sweep": sweep,
    }


def evaluate(root: Path, detector: FaceDetector, encoder: FaceEncoder) -> dict:
    gallery = defaultdict(list)
    attempts = defaultdict(list)
    seen = set()
    rejected = Counter()
    timings = defaultdict(lambda: [[], []])

    def feature(path: Path, light: str) -> np.ndarray | None:
        pixels = cv2.imread(str(path))
        if pixels is None:
            raise ValueError("Unreadable evaluation image.")
        digest = hashlib.sha256(pixels).digest()
        if digest in seen:
            raise ValueError("Duplicate image. Use distinct sessions and frames.")
        seen.add(digest)
        start = perf_counter()
        faces = detector.detect(pixels)
        timings[light][0].append((perf_counter() - start) * 1000)
        reason = rejection_reason(pixels, faces)
        if reason:
            rejected[reason] += 1
            return None
        start = perf_counter()
        vector = encoder.encode(pixels, faces[0])
        timings[light][1].append((perf_counter() - start) * 1000)
        return vector

    def images(pattern: str):
        for path in sorted(root.glob(pattern)):
            if path.suffix.lower() in {".jpg", ".jpeg", ".png"} and path.is_file():
                if not path.resolve().is_relative_to(root.resolve()):
                    raise ValueError("Evaluation image outside dataset.")
                yield path

    for path in images("gallery/*/*"):
        alias = path.parent.name.casefold()
        vector = feature(path, "gallery")
        if vector is None:
            raise ValueError("Gallery image failed quality checks. Review the gallery.")
        gallery[alias].append(vector)
    if not gallery:
        raise ValueError("Expected gallery/<alias>/<image>.")
    profiles = {name: np.stack(values) for name, values in gallery.items()}
    for path in images("probes/*/*/*"):
        light = path.parent.parent.name
        if light not in {"bright", "dim", "normal", "backlit"}:
            raise ValueError("Use bright, dim, normal or backlit lighting labels.")
        vector = feature(path, light)
        scores = (
            None
            if vector is None
            else np.array(
                [
                    float(np.clip(np.median(samples @ vector), -1, 1))
                    for samples in profiles.values()
                ]
            )
        )
        attempts[light].append((path.parent.name.casefold(), scores))
    if not attempts:
        raise ValueError("Expected probes/<light>/<alias>/<image>.")
    thresholds = sorted(
        {0.25, 0.30, 0.363, 0.4, 0.45, 0.50, 0.60, load_recognition().similarity_threshold}
    )
    all_rows = [row for group in attempts.values() for row in group]
    return {
        "gallery_people": len(profiles),
        "gallery_images": sum(map(len, gallery.values())),
        "probe_people": len({alias for alias, _ in all_rows}),
        "probe_images": len(all_rows),
        "quality_failures": dict(rejected),
        "all": summarize(list(profiles), all_rows, thresholds),
        "lighting": {
            key: summarize(list(profiles), group, thresholds) for key, group in attempts.items()
        },
        "timings_ms": {
            key: {"detect": distribution(d), "encode": distribution(e)}
            for key, (d, e) in timings.items()
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=100)
    parser.add_argument("--dataset", type=Path)
    parser.add_argument(
        "--consent",
        action="store_true",
        help="Confirm everyone consented to this dataset evaluation.",
    )
    args = parser.parse_args()
    if args.dataset and not args.consent:
        parser.error("Only use consented images. Confirm with --consent.")
    if args.iterations < 1:
        parser.error("Specify at least one iteration.")
    detector = FaceDetector(load_confidence())
    encoder = FaceEncoder()
    report = {"timing": benchmark(detector, encoder, args.iterations)}
    if args.dataset:
        report["single_frame"] = evaluate(args.dataset, detector, encoder)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
