"""Live adaptive learning coordinator connecting baselines, anomaly, drift, and ML."""

from __future__ import annotations

import logging
import math
import os
import threading
import time
from collections import deque

from engine.detection.anomaly.contextual_detector import ContextualAnomalyDetector
from engine.detection.anomaly.isolation_forest_detector import IsolationForestAnomalyDetector
from engine.detection.anomaly.statistical_detector import StatisticalAnomalyDetector
from engine.detection.anomaly.unified_event import EventEvidenceBuilder, UnifiedSecurityEvent
from engine.features.feature_extractor import global_feature_extractor
from engine.IDS.dedupe import AlertDeduplicator
from engine.learning.baseline.asset_profile import AssetProfile
from engine.learning.baseline.statistical_baseline import StatisticalBaseline
from engine.learning.drift.drift_detector import ConceptDriftDetector
from engine.learning.feedback.feedback_manager import global_feedback_manager
from engine.learning.model_persistence import get_models_dir, load_learning_state, save_learning_state
from engine.learning.security.poisoning_guard import global_poisoning_guard
from engine.learning.security.trust_gate import global_trust_gate
from engine.models.governance import global_governance_manager

logger = logging.getLogger(__name__)

FEATURE_METRICS = ("packets_per_second", "bytes_per_second", "syn_ratio", "rst_ratio")
DEFAULT_ANOMALY_THRESHOLD = 0.85
DEFAULT_MIN_RETRAIN_SAMPLES = 50
DEFAULT_MIN_WARMUP_SAMPLES = 30
DEFAULT_ALERT_COOLDOWN_SECONDS = 60.0
DEFAULT_MIN_ALERT_PACKETS = 5
DEFAULT_MIN_ALERT_DURATION = 1.0
DEFAULT_MAX_ASSETS = 2_000
DEFAULT_MAX_TRAINING_BUFFER = 5_000


def _env_float(name, default):
    try:
        value = float(os.getenv(name, "").strip() or default)
        return value if math.isfinite(value) else default
    except ValueError:
        return default


def _env_int(name, default):
    try:
        value = int(os.getenv(name, "").strip() or default)
        return value if value > 0 else default
    except ValueError:
        return default


class AdaptiveLearningPipeline:
    """Connects flow feature extraction → anomaly scoring → trust gate → online learning."""

    def __init__(
        self,
        *,
        models_dir=None,
        anomaly_threshold=None,
        min_retrain_samples=None,
        min_warmup_samples=None,
        alert_cooldown_seconds=None,
        persist=True,
        event_callback=None,
    ):
        self._lock = threading.RLock()
        self.models_dir = models_dir or get_models_dir()
        self.persist = persist
        self.anomaly_threshold = (
            _env_float("FIREWALL_ANOMALY_THRESHOLD", DEFAULT_ANOMALY_THRESHOLD)
            if anomaly_threshold is None
            else float(anomaly_threshold)
        )
        self.min_retrain_samples = (
            _env_int("FIREWALL_ML_RETRAIN_MIN_SAMPLES", DEFAULT_MIN_RETRAIN_SAMPLES)
            if min_retrain_samples is None
            else int(min_retrain_samples)
        )
        self.min_warmup_samples = (
            _env_int("FIREWALL_ML_WARMUP_SAMPLES", DEFAULT_MIN_WARMUP_SAMPLES)
            if min_warmup_samples is None
            else int(min_warmup_samples)
        )
        self.alert_cooldown_seconds = (
            _env_float("FIREWALL_ANOMALY_COOLDOWN_SECONDS", DEFAULT_ALERT_COOLDOWN_SECONDS)
            if alert_cooldown_seconds is None
            else float(alert_cooldown_seconds)
        )
        self._alert_deduplicator = AlertDeduplicator(max_entries=5_000)
        self.event_callback = event_callback

        self.baselines: dict[str, StatisticalBaseline] = {}
        self.profiles: dict[str, AssetProfile] = {}
        self.drift_detectors: dict[str, ConceptDriftDetector] = {}
        self.training_buffer: deque[list[float]] = deque(maxlen=DEFAULT_MAX_TRAINING_BUFFER)
        self.recent_vectors: dict[str, list[float]] = {}
        self.drift_events: deque[dict] = deque(maxlen=200)
        self.rejected_count = 0
        self.accepted_count = 0
        self.samples_since_retrain = 0
        self.model_version = 0

        self.isolation_forest = IsolationForestAnomalyDetector()
        self.contextual_detector = ContextualAnomalyDetector()

        if self.persist:
            self._load_persisted_state()

    def _load_persisted_state(self):
        loaded_baselines, loaded_profiles = load_learning_state(self.models_dir)
        self.baselines.update(loaded_baselines)
        self.profiles.update(loaded_profiles)
        for ip in set(self.baselines) | set(self.profiles):
            self.drift_detectors.setdefault(ip, ConceptDriftDetector(delta=0.5, threshold=25.0))
        model_path = self.models_dir / "isolation_forest.joblib"
        if self.isolation_forest.load(model_path):
            self.model_version = max(1, self.model_version)
            global_governance_manager.register_model(
                model_id="iforest-main",
                model_name="IsolationForest Traffic Anomaly",
                version=f"{self.model_version}.0.0",
                dataset_version=f"loaded-{self.isolation_forest.training_samples}",
                status="PRODUCTION",
                artifact_path=str(model_path),
                validation_metrics={"training_samples": self.isolation_forest.training_samples},
            )

    def _emit(self, topic, payload):
        if self.event_callback is not None:
            try:
                self.event_callback(topic, payload)
            except Exception:
                logger.debug("learning event callback failed for %s", topic)

    def _ensure_asset_state(self, ip, role="OBSERVED_ENDPOINT", criticality="MEDIUM"):
        if ip not in self.baselines and len(self.baselines) >= DEFAULT_MAX_ASSETS:
            oldest = min(self.profiles, key=lambda k: self.profiles[k].last_updated, default=None)
            if oldest:
                self.baselines.pop(oldest, None)
                self.profiles.pop(oldest, None)
                self.drift_detectors.pop(oldest, None)
        if ip not in self.baselines:
            self.baselines[ip] = StatisticalBaseline(alpha=0.1)
        if ip not in self.profiles:
            self.profiles[ip] = AssetProfile(ip=ip, role=role, criticality=criticality)
        if ip not in self.drift_detectors:
            self.drift_detectors[ip] = ConceptDriftDetector(delta=0.5, threshold=25.0)
        return self.baselines[ip], self.profiles[ip], self.drift_detectors[ip]

    @staticmethod
    def _feature_vector(features):
        return [float(features.get(metric) or 0.0) for metric in FEATURE_METRICS]

    def process_flow(self, flow_dict, *, is_quarantined=False, is_known_malicious=False, is_active_incident=False):
        """Score one flow, emit anomaly/drift events, and learn only from trusted samples."""
        if not isinstance(flow_dict, dict):
            return None
        asset_ip = flow_dict.get("src_ip") or flow_dict.get("dst_ip")
        if not asset_ip:
            return None

        features = global_feature_extractor.extract_from_flow(flow_dict)
        vec = self._feature_vector(features)

        with self._lock:
            baseline, profile, drift_detector = self._ensure_asset_state(asset_ip)
            stat_detector = StatisticalAnomalyDetector(baseline)
            stat_score, stat_details = stat_detector.compute_anomaly_score(features)
            iforest_score = self.isolation_forest.predict_anomaly_score(vec)
            raw_score = (
                round(0.6 * stat_score + 0.4 * iforest_score, 4)
                if self.isolation_forest.fitted
                else stat_score
            )
            final_score, context_details = self.contextual_detector.compute_contextual_score(
                raw_score, profile, features
            )

            anomaly_event = None
            flow_pkts = int(flow_dict.get("packet_count") or 0)
            flow_dur = float(flow_dict.get("duration") or 0.0)
            warmed_up = profile.sample_count >= self.min_warmup_samples
            mature_flow = flow_pkts >= DEFAULT_MIN_ALERT_PACKETS and flow_dur >= DEFAULT_MIN_ALERT_DURATION
            if warmed_up and mature_flow and final_score >= self.anomaly_threshold:
                dedupe_key = (
                    flow_dict.get("src_ip") or asset_ip,
                    flow_dict.get("dst_ip") or "0.0.0.0",
                    flow_dict.get("dst_port") or 0,
                    "BEHAVIORAL_ANOMALY",
                )
                if self._alert_deduplicator.should_emit(dedupe_key, self.alert_cooldown_seconds):
                    evidence = EventEvidenceBuilder.build_evidence({
                        "stat_score": stat_score,
                        "iforest_score": iforest_score,
                        "max_z_score": stat_details.get("max_z_score"),
                        "context_reasons": context_details.get("reasons", []),
                    })
                    severity = "CRITICAL" if final_score >= 0.95 else ("HIGH" if final_score >= 0.90 else "MEDIUM")
                    evt = UnifiedSecurityEvent(
                        event_type="BEHAVIORAL_ANOMALY",
                        source_ip=flow_dict.get("src_ip") or asset_ip,
                        destination_ip=flow_dict.get("dst_ip") or "0.0.0.0",
                        source_port=flow_dict.get("src_port") or 0,
                        destination_port=flow_dict.get("dst_port") or 0,
                        protocol=flow_dict.get("protocol") or "IP",
                        asset_id=f"ASSET-{asset_ip}",
                        flow_id=flow_dict.get("flow_id"),
                        detector="AdaptiveAnomalyPipeline",
                        severity=severity,
                        anomaly_score=final_score,
                        threat_score=int(round(final_score * 100)),
                        confidence=max(0.5, min(0.99, profile.confidence or 0.5)),
                        evidence=evidence,
                        source_category="anomaly",
                        recommended_action="INVESTIGATE" if severity == "MEDIUM" else "TEMPORARY_BLOCK",
                    )
                    anomaly_event = evt.to_dict()
                    self.recent_vectors[evt.event_id] = vec
                    if len(self.recent_vectors) > 2000:
                        self.recent_vectors.pop(next(iter(self.recent_vectors)))
                    self._emit("anomaly.detected", anomaly_event)

            # Anti-poisoning trust gate before updating baselines or ML buffer.
            # During initial cold-start warmup, still learn non-malicious traffic
            # so normal HTTPS bursts don't permanently freeze baselines at idle rates.
            effective_score = final_score if warmed_up else min(final_score, 0.25)
            observation = {
                "anomaly_score": effective_score,
                "is_quarantined": is_quarantined,
                "is_known_malicious": is_known_malicious,
                "is_active_incident": is_active_incident,
                "behavior_stability": profile.stability_score,
            }
            gate = global_trust_gate.evaluate_observation(observation)
            if not gate["learn_allowed"]:
                self.rejected_count += 1
                self._emit("learning.rejected", {"asset_ip": asset_ip, **gate})
                return {
                    "asset_ip": asset_ip,
                    "anomaly_score": final_score,
                    "learned": False,
                    "gate": gate,
                    "anomaly_event": anomaly_event,
                    "drift_event": None,
                }

            # Bounded EWMA updates via PoisoningGuard
            for metric, value in zip(FEATURE_METRICS, vec):
                existing = baseline.get_metric_stats(metric)
                if existing is not None:
                    bounded, _, _ = global_poisoning_guard.check_bounded_update(existing["mean"], value)
                else:
                    bounded = value
                baseline.update_metric(metric, bounded)

            profile.observe(
                peer_ip=flow_dict.get("dst_ip"),
                dst_port=flow_dict.get("dst_port"),
                protocol=flow_dict.get("protocol"),
            )
            self.training_buffer.append(vec)
            self.accepted_count += 1
            self.samples_since_retrain += 1

            # Page-Hinkley concept drift detection on packets_per_second
            drifted, ph_stat = drift_detector.add_element(vec[0])
            drift_event = None
            if drifted:
                drift_event = {
                    "asset_ip": asset_ip,
                    "drift_type": "CONCEPT_DRIFT",
                    "metric": "packets_per_second",
                    "score": ph_stat,
                    "details": f"Page-Hinkley statistic {ph_stat} crossed threshold {drift_detector.threshold}",
                    "status": "OBSERVED",
                    "action_required": "REVIEW_ASSET_BASELINE",
                    "detected_at": time.time(),
                }
                self.drift_events.append(drift_event)
                drift_detector.reset()
                if self.persist:
                    try:
                        from storage.repositories.state_repo import save_drift_event

                        save_drift_event(drift_event)
                    except Exception:
                        pass
                self._emit("drift.detected", drift_event)

            self._emit("learning.observation", {"asset_ip": asset_ip, "anomaly_score": final_score})
            self._emit("baseline.updated", self.get_baseline_for(asset_ip))

            retrained = None
            if self.samples_since_retrain >= self.min_retrain_samples:
                retrained = self.retrain_model()

            return {
                "asset_ip": asset_ip,
                "anomaly_score": final_score,
                "learned": True,
                "gate": gate,
                "anomaly_event": anomaly_event,
                "drift_event": drift_event,
                "retrained": retrained,
            }

    def retrain_model(self, force=False):
        """Fit a candidate IsolationForest on trusted buffer + benign analyst feedback."""
        with self._lock:
            benign_feedback = [
                vec for vec in global_feedback_manager.get_training_vectors(
                    label_filter={"FALSE_POSITIVE", "BENIGN"}
                )
                if isinstance(vec, (list, tuple)) and len(vec) == len(FEATURE_METRICS)
            ]
            dataset = [
                vec for vec in (list(self.training_buffer) + benign_feedback)
                if isinstance(vec, (list, tuple)) and len(vec) == len(FEATURE_METRICS)
            ]
            if not force and len(dataset) < self.min_retrain_samples:
                return {"status": "SKIPPED", "reason": "insufficient trusted samples", "samples": len(dataset)}
            if len(dataset) < 10:
                return {"status": "SKIPPED", "reason": "need at least 10 samples", "samples": len(dataset)}

            candidate = IsolationForestAnomalyDetector()
            if not candidate.fit(dataset):
                return {"status": "FAILED", "reason": "model fit failed (scikit-learn unavailable or too few samples)"}

            # Sanity-check candidate output range before promoting.
            scores = [candidate.predict_anomaly_score(vec) for vec in dataset[: min(50, len(dataset))]]
            if not scores or any(not math.isfinite(s) for s in scores):
                return {"status": "REJECTED", "reason": "candidate produced non-finite scores"}

            mean_score = round(sum(scores) / len(scores), 4)
            self.model_version += 1
            version = f"{self.model_version}.0.0"
            model_path = self.models_dir / "isolation_forest.joblib"
            if self.persist:
                candidate.save(model_path)
                save_learning_state(self.baselines, self.profiles, self.models_dir)

            self.isolation_forest = candidate
            self.samples_since_retrain = 0
            metrics = {
                "training_samples": len(dataset),
                "feedback_samples": len(benign_feedback),
                "mean_train_anomaly_score": mean_score,
                "accuracy": round(max(0.0, 1.0 - min(0.5, mean_score)), 3),
                "false_positive_rate": round(sum(1 for s in scores if s >= self.anomaly_threshold) / len(scores), 4),
            }
            global_governance_manager.register_model(
                model_id="iforest-main",
                model_name="IsolationForest Traffic Anomaly",
                version=version,
                dataset_version=f"online-{len(dataset)}",
                status="PRODUCTION",
                artifact_path=str(model_path) if self.persist else None,
                validation_metrics=metrics,
            )
            return {"status": "PROMOTED", "version": version, "metrics": metrics}

    def get_feature_vector_for_event(self, event_id):
        with self._lock:
            return self.recent_vectors.get(event_id)

    def get_baseline_for(self, ip):
        with self._lock:
            baseline = self.baselines.get(ip)
            profile = self.profiles.get(ip)
            if not baseline or not profile:
                return None
            return {
                "ip": ip,
                "asset_ip": ip,
                "role": profile.role,
                "criticality": profile.criticality,
                "sample_count": profile.sample_count,
                "confidence": profile.confidence,
                "normal_services": sorted(profile.normal_services),
                "normal_protocols": sorted(profile.normal_protocols),
                "metrics": {m: baseline.get_metric_stats(m) for m in FEATURE_METRICS},
                "status": "STABLE_READY" if profile.sample_count >= 20 else "COLLECTING",
                "first_seen": profile.first_seen,
                "last_seen": profile.last_updated,
            }

    def list_baselines(self):
        with self._lock:
            return [self.get_baseline_for(ip) for ip in list(self.baselines.keys())]

    def list_drift_events(self):
        with self._lock:
            return list(self.drift_events)

    def status_summary(self):
        with self._lock:
            return {
                "status": "HEALTHY" if self.isolation_forest.fitted else "COLLECTING",
                "model_fitted": self.isolation_forest.fitted,
                "model_version": f"{self.model_version}.0.0" if self.model_version else "0.0.0",
                "tracked_assets": len(self.baselines),
                "training_buffer_size": len(self.training_buffer),
                "accepted_observations": self.accepted_count,
                "rejected_observations": self.rejected_count,
                "drift_event_count": len(self.drift_events),
            }


global_learning_pipeline = AdaptiveLearningPipeline()
