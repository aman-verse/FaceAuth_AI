from unittest.mock import Mock

import numpy as np
import pytest

from faceauth.detection.face_detector import Face, FaceDetector, annotate, rejection_reason
from faceauth.detection.model import MODEL, verify
from faceauth.utils.config_loader import load_confidence

FACE = Face((10, 10, 120, 120), (), 0.98)
FRAME = np.random.default_rng(8).integers(0, 256, (240, 320, 3), dtype=np.uint8)


@pytest.mark.parametrize(
    "faces,expected",
    [
        ([], "No face"),
        ([FACE, FACE], "Only one"),
        ([Face((0, 0, 50, 60), (), 0.9)], "Move closer"),
        ([Face((-1, 0, 110, 110), (), 0.9)], "Center"),
    ],
)
def test_reject(faces, expected):
    assert rejection_reason(FRAME, faces).startswith(expected)


@pytest.mark.parametrize("level,expected", [(0, "lighting"), (255, "lighting"), (120, "focus")])
def test_quality(level, expected):
    assert expected in rejection_reason(np.full_like(FRAME, level), [FACE])


def test_coordinates_and_annotation():
    detector = FaceDetector.__new__(FaceDetector)
    detector.engine = Mock()
    detector.engine.detect.return_value = 1, np.array([[10, 10, 120, 120, *range(10), 0.95]])
    faces = detector.detect(FRAME)
    detector.engine.setInputSize.assert_called_once_with((320, 240))
    assert faces[0].box == FACE.box
    assert faces[0].landmarks[-1] == (8, 9)
    assert faces[0].confidence == 0.95
    copy = FRAME.copy()
    assert annotate(copy, faces) == "Face quality OK"
    assert not np.array_equal(copy, FRAME)


def test_bad_weights():
    with pytest.raises(ValueError, match="checksum"):
        verify(b"invalid")


@pytest.mark.parametrize("bad", ["true", "0", "1.1"])
def test_threshold(bad):
    path = Mock()
    path.read_text.return_value = '{"detection":{"confidence":' + bad + "}}"
    with pytest.raises(ValueError):
        load_confidence(path)


@pytest.mark.skipif(not MODEL.exists(), reason="Download YuNet to run offline inference")
def test_yunet_offline():
    detector = FaceDetector(load_confidence())
    for shape in [(240, 320, 3), (480, 640, 3)]:
        assert detector.detect(np.zeros(shape, dtype=np.uint8)) == []
