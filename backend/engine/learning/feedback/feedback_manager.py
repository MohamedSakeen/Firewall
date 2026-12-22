"""Analyst feedback journal persisted in SQLite and linked to ML feature vectors."""

from __future__ import annotations

import logging
import time
import uuid

logger = logging.getLogger(__name__)


class FeedbackManager:
    """Manages analyst feedback (TRUE_POSITIVE, FALSE_POSITIVE, BENIGN, UNKNOWN)."""

    VALID_LABELS = {"TRUE_POSITIVE", "FALSE_POSITIVE", "BENIGN", "UNKNOWN"}

    def __init__(self, persist=True):
        self.feedback_journal = []
        self.training_dataset = []
        self._persist = persist

    def record_feedback(self, event_id, label, analyst_id="admin", reason="", feature_vector=None):
        if label not in self.VALID_LABELS:
            raise ValueError(f"Invalid feedback label '{label}'. Must be one of {self.VALID_LABELS}")

        record = {
            "feedback_id": f"FB-{uuid.uuid4().hex[:8].upper()}",
            "event_id": event_id,
            "analyst_id": analyst_id,
            "label": label,
            "reason": reason,
            "timestamp": time.time(),
            "feature_vector": list(feature_vector) if feature_vector else None,
        }

        self.feedback_journal.append(record)
        if self._persist:
            try:
                from storage.repositories.state_repo import save_feedback

                save_feedback(record)
            except Exception:
                logger.warning("could not persist feedback %s", record["feedback_id"])

        if label in {"TRUE_POSITIVE", "FALSE_POSITIVE", "BENIGN"} and record["feature_vector"]:
            self.training_dataset.append({
                "feature_vector": record["feature_vector"],
                "label": 1 if label == "TRUE_POSITIVE" else 0,
                "timestamp": record["timestamp"],
            })

        return record

    def list_feedback(self, limit=200):
        if self._persist:
            try:
                from storage.repositories.state_repo import list_feedback

                return list_feedback(limit=limit)
            except Exception:
                pass
        return list(self.feedback_journal)[-limit:]

    def get_false_positives(self):
        return [f for f in self.list_feedback(limit=500) if f["label"] == "FALSE_POSITIVE"]

    def get_training_vectors(self, label_filter=None):
        vectors = []
        for entry in self.list_feedback(limit=500):
            vec = entry.get("feature_vector")
            if not vec:
                continue
            if label_filter is None or entry.get("label") in label_filter:
                vectors.append(vec)
        return vectors

    def get_staged_dataset_count(self):
        return len(self.training_dataset)


global_feedback_manager = FeedbackManager()
