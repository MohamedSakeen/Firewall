"""Multidimensional anomaly detector with IsolationForest + safe persistence."""

from __future__ import annotations

import math
from pathlib import Path


class IsolationForestAnomalyDetector:
    """IsolationForest detector with persistence and distance fallback."""

    def __init__(self, contamination=0.05):
        self.contamination = contamination
        self.model = None
        self.fitted = False
        self.training_samples = 0

        try:
            from sklearn.ensemble import IsolationForest

            self.model = IsolationForest(contamination=self.contamination, random_state=42)
        except ImportError:
            self.model = None

    @staticmethod
    def _clean_vector(feature_vector):
        cleaned = []
        for value in feature_vector:
            try:
                num = float(value)
            except (TypeError, ValueError):
                num = 0.0
            if not math.isfinite(num):
                num = 0.0
            cleaned.append(num)
        return cleaned

    def fit(self, feature_matrix):
        """Fit model on historical feature vectors [[pps, bps, syn_ratio, rst_ratio], ...]."""
        cleaned_matrix = [self._clean_vector(vec) for vec in feature_matrix if isinstance(vec, (list, tuple)) and len(vec) == 4]
        if len(cleaned_matrix) < 10:
            return False
        if self.model is not None:
            self.model.fit(cleaned_matrix)
            self.fitted = True
            self.training_samples = len(cleaned_matrix)
            return True
        return False

    def predict_anomaly_score(self, feature_vector):
        """Return normalized anomaly score (0.0 to 1.0) for a 4D feature vector."""
        vec = self._clean_vector(feature_vector)
        if self.fitted and self.model is not None:
            raw_score = float(-self.model.score_samples([vec])[0])
            if not math.isfinite(raw_score):
                return 0.0
            norm_score = max(0.0, min(1.0, (raw_score - 0.35) / 0.45))
            return round(norm_score, 4)

        norm = math.sqrt(sum(x ** 2 for x in vec))
        return round(min(1.0, norm / 1000.0), 4)

    def save(self, path: str | Path) -> bool:
        if not self.fitted or self.model is None:
            return False
        try:
            import joblib
        except ImportError:
            return False
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        joblib.dump(
            {
                "model": self.model,
                "contamination": self.contamination,
                "training_samples": self.training_samples,
            },
            tmp,
        )
        tmp.replace(target)
        return True

    def load(self, path: str | Path) -> bool:
        target = Path(path)
        if not target.is_file():
            return False
        try:
            import joblib

            blob = joblib.load(target)
        except Exception:
            return False
        if not isinstance(blob, dict) or blob.get("model") is None:
            return False
        self.model = blob["model"]
        self.contamination = blob.get("contamination", self.contamination)
        self.training_samples = int(blob.get("training_samples", 0))
        self.fitted = True
        return True
