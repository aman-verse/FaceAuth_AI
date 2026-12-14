import numpy as np

from faceauth.recognition.face_encoder import normalize
from faceauth.recognition.face_matcher import Profiles, cosine_similarity
from faceauth.utils.config_loader import RecognitionSettings


class Enrollment:
    """Stage only accepted embeddings until the user confirms registration."""

    def __init__(self, settings: RecognitionSettings):
        self.settings = settings
        self.samples: list[np.ndarray] = []
        self.last_time = float("-inf")

    @property
    def complete(self) -> bool:
        return len(self.samples) == self.settings.sample_count

    def add(self, vector: np.ndarray, now: float) -> str:
        if self.complete:
            return "Samples ready"
        if now - self.last_time < 0.35:
            return "Vary your angle slightly"
        sample = normalize(vector)
        if self.samples:
            if cosine_similarity(sample, self.samples[0]) < self.settings.similarity_threshold:
                return "Return to your starting pose"
            if cosine_similarity(sample, self.samples[-1]) >= 0.995:
                return "Vary your angle slightly"
        self.samples.append(sample)
        self.last_time = now
        return "Sample accepted"

    def commit(self, name: str, profiles: Profiles) -> None:
        if not self.complete:
            raise ValueError("Enrollment is incomplete.")
        if not name.strip() or any(key.casefold() == name.casefold() for key in profiles):
            raise ValueError("Choose a unique name.")
        samples = np.stack(self.samples)
        for existing in profiles.values():
            if np.median(samples @ existing.T) >= self.settings.similarity_threshold:
                raise ValueError("Possible duplicate face. Check existing profiles.")
        profiles[name] = samples
        self.samples.clear()
