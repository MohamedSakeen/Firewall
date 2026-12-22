"""SQLite-backed model governance registry shared across API and worker."""

from __future__ import annotations

import logging
import time

logger = logging.getLogger(__name__)


class ModelGovernanceManager:
    """Tracks ML model lifecycle, dataset lineage, drift metrics, and promotion."""

    STAGES = ["UNKNOWN", "DEVELOPMENT", "CANDIDATE", "SHADOW", "VALIDATED", "PRODUCTION", "DEPRECATED", "ROLLED_BACK"]

    def __init__(self, persist=True):
        self.registered_models = {}
        self._persist = persist

    def _sync_from_db(self):
        if not self._persist:
            return
        try:
            from storage.repositories.state_repo import list_model_records

            for rec in list_model_records():
                self.registered_models[rec["model_id"]] = rec
        except Exception:
            logger.debug("model registry DB load skipped")

    def _save(self, info):
        if not self._persist:
            return
        try:
            from storage.repositories.state_repo import upsert_model_record

            upsert_model_record(info)
        except Exception:
            logger.warning("could not persist model record %s", info.get("model_id"))

    def register_model(self, model_id, model_name, version=None, dataset_version=None, status=None, validation_metrics=None, artifact_path=None):
        now = time.time()
        info = {
            "model_id": model_id,
            "name": model_name,
            "version": version,
            "dataset_version": dataset_version,
            "status": status if status in self.STAGES else "UNKNOWN",
            "artifact_path": artifact_path,
            "registered_at": now,
            "last_promoted": now if status == "PRODUCTION" else None,
            "updated_at": now,
            "validation_metrics": validation_metrics or {},
        }
        self.registered_models[model_id] = info
        self._save(info)
        return info

    def promote_stage(self, model_id, target_stage):
        if target_stage not in self.STAGES:
            raise ValueError(f"Invalid target stage '{target_stage}'")
        if model_id in self.registered_models:
            self.registered_models[model_id]["status"] = target_stage
            self.registered_models[model_id]["last_promoted"] = time.time()
            self.registered_models[model_id]["updated_at"] = time.time()
            self._save(self.registered_models[model_id])
            return True
        return False

    def list_models(self):
        self._sync_from_db()
        return list(self.registered_models.values())


global_governance_manager = ModelGovernanceManager()
