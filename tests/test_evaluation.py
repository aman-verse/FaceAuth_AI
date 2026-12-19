import json
from unittest.mock import Mock

import cv2
import numpy as np
import pytest

from faceauth.detection.face_detector import Face
from faceauth.recognition.face_matcher import Recognition, identify
from faceauth.utils.config_loader import RecognitionSettings
from scripts.evaluate import evaluate, main, summarize


@pytest.mark.parametrize("sizes", [[15, 20, 25], [20, 20, 20], [20]])
def test_matcher_matches_reference(sizes):
    rng = np.random.default_rng(12)
    profiles = {}
    for idx, count in enumerate(sizes):
        samples = rng.normal(size=(count, 128)).astype(np.float32)
        profiles[str(idx)] = samples / np.linalg.norm(samples, axis=1, keepdims=True)
    for threshold in (0.01, 0.1, 0.363):
        matcher = Recognition(profiles, RecognitionSettings(threshold, 2, 20))
        for probe in profiles["0"]:
            expected = identify(probe, profiles, threshold)
            matcher.update(probe)
            actual = matcher.update(probe)
            assert actual.name == expected.name
            assert actual.score == pytest.approx(expected.score, abs=1e-6)


def test_rates_include_rejections_and_ambiguity():
    rows = [
        ("a", np.array([0.8, 0.4])),
        ("a", None),
        ("a", np.array([0.1, 0.8])),
        ("new", np.array([0.6, 0.1])),
        ("new", None),
    ]
    result = summarize(["a", "b"], rows, [0.3, 0.5, 0.7])
    assert result["genuine"]["n"] == 2
    assert result["impostor"]["n"] == 4
    assert result["quality_rejected"] == 2
    low, mid, high = result["sweep"]
    assert low["FRR"] == 1 and mid["FRR"] == pytest.approx(2 / 3)
    assert mid["wrong_identity"] == 1
    assert mid["FAR"] == 0.5 and high["FAR"] == 0
    assert summarize(["a"], [("a", None)], [0.4])["sweep"][0]["FAR"] is None


def test_requires_consent(monkeypatch):
    monkeypatch.setattr("sys.argv", ["evaluate", "--dataset", "unused"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2


def test_dataset_groups_privacy_and_duplicate_rejection(database_file):
    root = database_file.parent
    detector, encoder = Mock(), Mock()
    detector.detect.return_value = [Face((10, 10, 120, 120), (), 0.99)]
    encoder.encode.return_value = np.eye(128)[0]
    rng = np.random.default_rng(23)
    for path in ("gallery/sample_alias", "probes/normal/sample_alias", "probes/dim/visitor"):
        folder = root / path
        folder.mkdir(parents=True)
        frame = rng.integers(0, 256, (150, 150, 3), dtype=np.uint8)
        assert cv2.imwrite(str(folder / "test.png"), frame)
    report = evaluate(root, detector, encoder)
    assert report["probe_people"] == 2
    assert report["lighting"]["dim"]["unknown"] == 1
    assert report["lighting"]["normal"]["known"] == 1
    assert "sample_alias" not in json.dumps(report)
    assert cv2.imwrite(str(folder / "copy.png"), frame)
    with pytest.raises(ValueError, match="Duplicate"):
        evaluate(root, detector, encoder)
