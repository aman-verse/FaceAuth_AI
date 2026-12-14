from unittest.mock import Mock

import numpy as np
import pytest

from faceauth.detection.face_detector import Face
from faceauth.recognition.face_encoder import FaceEncoder, normalize
from faceauth.recognition.face_matcher import Recognition, cosine_similarity, identify
from faceauth.recognition.model import MODEL, verify
from faceauth.recognition.session import Session
from faceauth.services.enrollment_service import Enrollment
from faceauth.utils.config_loader import RecognitionSettings, load_recognition

SETTINGS = RecognitionSettings(0.363, 5, 20)
A, B, C = np.eye(128, dtype=np.float32)[:3]
PROFILES = {"A": np.stack([A] * 20), "B": np.stack([B] * 20)}
FACE = Face((10, 10, 130, 130), ((55, 60), (95, 60), (75, 85), (58, 105), (92, 105)), 0.99)
FRAME = np.random.default_rng(4).integers(0, 256, (160, 160, 3), dtype=np.uint8)


def fill(pending: Enrollment) -> None:
    for i in range(pending.settings.sample_count):
        assert pending.add(A + 0.2 * np.eye(128)[i + 1], i) == "Sample accepted"


def test_cosine_and_rejection():
    assert cosine_similarity(A * 2, A * 3) == pytest.approx(1)
    assert cosine_similarity(A, B) == 0
    assert cosine_similarity(A, -A) == -1
    assert identify(A, {}, 0.363).name is None
    assert identify(C, PROFILES, 0.363).name is None
    assert identify(A + B, PROFILES, 0.363).name is None
    assert identify(2 * B, PROFILES, 0.363).name == "B"
    assert identify(A + C, PROFILES, 0.8).name is None
    assert identify(A + C, PROFILES, 0.7).name == "A"


@pytest.mark.parametrize("bad", [np.zeros(128), A * np.nan, np.ones(127), np.ones((2, 128))])
def test_invalid_embedding(bad):
    with pytest.raises(ValueError):
        normalize(bad)


def test_median_ignores_one_outlier():
    assert identify(B, {"A": np.stack([A, A, B])}, 0.363).name is None


def test_unknown_and_changed_identity_reset():
    matcher = Recognition(PROFILES, SETTINGS)
    for sample in [A] * 4 + [B] * 4 + [C] + [B] * 4:
        assert matcher.update(sample).name is None
    assert matcher.update(B).name == "B"
    assert matcher.update(A).name is None


def test_quality_gate_and_streak_reset():
    encoder = Mock()
    encoder.encode.return_value = A
    session = Session(encoder, PROFILES, SETTINGS)
    for _ in range(4):
        assert session.process(FRAME.copy(), [FACE]).startswith("Checking")
    for faces, frame in [([], FRAME), ([FACE, FACE], FRAME), ([FACE], np.zeros_like(FRAME))]:
        session.process(frame.copy(), faces)
        assert session.matcher.streak == 0
    assert encoder.encode.call_count == 4
    assert "Checking 1/5" in session.process(FRAME.copy(), [FACE])
    encoder.encode.return_value = C
    assert session.process(FRAME.copy(), [FACE]).startswith("Unknown")


def test_session_enrollment_to_stable_name(monkeypatch):
    monkeypatch.setattr("faceauth.recognition.session.perf_counter", iter(range(20)).__next__)
    encoder = Mock()
    samples = iter(A + 0.2 * np.eye(128)[i + 1] for i in range(20))

    def encode(frame, face):
        assert np.array_equal(frame, FRAME)
        return next(samples, A)

    encoder.encode.side_effect = encode
    profiles = {}
    pending = Enrollment(SETTINGS)
    capture = Session(encoder, profiles, SETTINGS, pending)
    capture.process(FRAME.copy(), [FACE, FACE])
    encoder.encode.assert_not_called()
    for i in range(20):
        assert f"{i + 1}/20" in capture.process(FRAME.copy(), [FACE])
    pending.commit("Alex", profiles)
    check = Session(encoder, profiles, SETTINGS)
    for _ in range(4):
        assert "Alex" not in check.process(FRAME.copy(), [FACE])
    assert check.process(FRAME.copy(), [FACE]).startswith("Alex   cosine")


def test_enrollment_filters_and_incomplete_commit():
    pending = Enrollment(SETTINGS)
    pending.add(A, 0)
    pending.add(A + 0.2 * B, 0.1)
    pending.add(A, 1)
    pending.add(B, 2)
    assert len(pending.samples) == 1
    with pytest.raises(ValueError, match="incomplete"):
        pending.commit("Alex", {})


def test_enroll_match_and_prevent_duplicate():
    profiles = {}
    pending = Enrollment(SETTINGS)
    fill(pending)
    pending.commit("Alex", profiles)
    assert profiles["Alex"].shape == (20, 128)
    assert identify(A, profiles, 0.363).name == "Alex"
    fill(duplicate := Enrollment(SETTINGS))
    with pytest.raises(ValueError, match="unique"):
        duplicate.commit("alex", profiles)
    with pytest.raises(ValueError, match="duplicate"):
        duplicate.commit("Another", profiles)
    assert list(profiles) == ["Alex"]


@pytest.mark.parametrize(
    "args",
    [(True, 5, 20), (float("nan"), 5, 20), (0, 5, 20), (1, 1, 20), (0.4, 2, 14), (0.4, 2, 31)],
)
def test_bad_config(args):
    with pytest.raises(ValueError):
        RecognitionSettings(*args)


def test_corrupt_model():
    with pytest.raises(ValueError, match="checksum"):
        verify(b"wrong")


@pytest.mark.skipif(not MODEL.exists(), reason="Download SFace to test inference")
def test_real_sface_alignment_and_normalization():
    encoder = FaceEncoder()
    original = FRAME.copy()
    embedding = encoder.encode(FRAME, FACE)
    assert embedding.shape == (128,)
    assert np.linalg.norm(embedding) == pytest.approx(1)
    assert np.array_equal(FRAME, original)
    assert cosine_similarity(embedding, encoder.encode(FRAME, FACE)) == pytest.approx(1)
    assert load_recognition().sample_count >= 15
