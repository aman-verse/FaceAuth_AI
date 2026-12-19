from dataclasses import dataclass

import numpy as np

from faceauth.recognition.face_encoder import normalize
from faceauth.utils.config_loader import RecognitionSettings

Profiles = dict[str, np.ndarray]


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.clip(normalize(a) @ normalize(b), -1, 1))


@dataclass(frozen=True)
class Match:
    name: str | None
    score: float | None


def identify(vector: np.ndarray, profiles: Profiles, threshold: float) -> Match:
    """Require exactly one profile with a passing median similarity."""
    probe = normalize(vector)
    passing = []
    best = None
    for name, samples in profiles.items():
        # Enrollment stores one normalized embedding per row.
        score = float(np.clip(np.median(samples @ probe), -1, 1))
        if best is None or score > best:
            best = score
        if score >= threshold:
            passing.append(name)
    return Match(passing[0] if len(passing) == 1 else None, best)


class Recognition:
    """Only report a name after consecutive matches for the same profile."""

    def __init__(self, profiles: Profiles, settings: RecognitionSettings):
        self.profiles = profiles
        self.settings = settings
        # A session uses a fixed gallery. Batch equal-sized profiles in a single pass.
        self.names = tuple(profiles)
        self.batch = None
        if len(profiles) > 1 and len({len(v) for v in profiles.values()}) == 1:
            self.batch = np.stack(list(profiles.values()))
        self.reset()

    def reset(self) -> None:
        self.candidate: str | None = None
        self.streak = 0

    def update(self, vector: np.ndarray) -> Match:
        threshold = self.settings.similarity_threshold
        if self.batch is None:
            match = identify(vector, self.profiles, threshold)
        else:
            scores = np.median(self.batch @ normalize(vector), axis=1).astype(float)
            np.clip(scores, -1, 1, out=scores)
            passing = np.flatnonzero(scores >= threshold)
            name = self.names[passing[0]] if len(passing) == 1 else None
            match = Match(name, float(scores.max()))
        if match.name is None:
            self.reset()
            return match
        if match.name != self.candidate:
            self.reset()
            self.candidate = match.name
        self.streak += 1
        if self.streak < self.settings.required_consecutive_frames:
            return Match(None, match.score)
        return match
