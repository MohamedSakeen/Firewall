"""Adaptive learning API exposing real EWMA baselines, drift, ML models, and feedback."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user

from api.services.live_store import global_live_store
from engine.intelligence.assets.asset_manager import global_asset_manager
from engine.learning.feedback.feedback_manager import global_feedback_manager
from engine.learning.pipeline import global_learning_pipeline
from engine.learning.security.trust_gate import global_trust_gate
from engine.models.governance import global_governance_manager

learning_bp = Blueprint("learning", __name__, url_prefix="/api/learning")

TRUST_FIELDS = ("anomaly_score", "threat_score", "is_quarantined", "is_malicious", "behavior_stability")
ASSET_FIELDS = ("hostname", "role", "criticality", "segment", "owner")


@learning_bp.route("/baselines", methods=["GET"])
def get_baselines():
    metadata = {asset.get("ip"): asset for asset in global_asset_manager.list_all_assets()}
    ml_baselines = {b["ip"]: b for b in global_learning_pipeline.list_baselines() if b}
    merged = {}

    for ip, record in ml_baselines.items():
        asset = metadata.get(ip, {})
        item = dict(record)
        for field in ASSET_FIELDS:
            if not item.get(field):
                item[field] = asset.get(field, "")
        merged[ip] = item

    for baseline in global_live_store.baselines():
        ip = baseline.get("ip")
        if ip in merged:
            continue
        asset = metadata.get(ip, {})
        record = dict(baseline)
        record["asset_ip"] = ip
        for field in ASSET_FIELDS:
            record[field] = asset.get(field, "")
        merged[ip] = record

    return jsonify({"baselines": list(merged.values()), "status": global_learning_pipeline.status_summary()})


@learning_bp.route("/drift", methods=["GET"])
def get_drift():
    events = list(global_learning_pipeline.list_drift_events()) + global_live_store.drift_snapshot()
    try:
        from storage.repositories.state_repo import list_drift_events

        seen = {(e.get("asset_ip"), e.get("detected_at")) for e in events}
        for row in list_drift_events(limit=100):
            key = (row.get("asset_ip"), row.get("detected_at"))
            if key not in seen:
                events.append(row)
    except Exception:
        pass
    events.sort(key=lambda e: float(e.get("detected_at") or 0), reverse=True)
    return jsonify({"drift_events": events[:200]})


@learning_bp.route("/trust-gate", methods=["POST"])
def evaluate_trust():
    data = request.get_json(silent=True) or {}
    missing = [field for field in TRUST_FIELDS if field not in data]
    if missing:
        return jsonify({"status": "ERROR", "message": "missing fields: " + ", ".join(missing)}), 400

    sample = {field: data[field] for field in TRUST_FIELDS}
    for field in ("anomaly_score", "threat_score", "behavior_stability"):
        if isinstance(sample[field], bool) or not isinstance(sample[field], (int, float)):
            return jsonify({"status": "ERROR", "message": f"invalid {field}"}), 400
    for field in ("is_quarantined", "is_malicious"):
        if not isinstance(sample[field], bool):
            return jsonify({"status": "ERROR", "message": f"invalid {field}"}), 400

    observation = {
        "anomaly_score": sample["anomaly_score"],
        "threat_score": sample["threat_score"],
        "is_quarantined": sample["is_quarantined"],
        "is_known_malicious": sample["is_malicious"],
        "behavior_stability": sample["behavior_stability"],
    }
    result = global_trust_gate.evaluate_observation(observation)
    return jsonify({
        "sample": sample,
        "is_trusted": result["learn_allowed"],
        "trust_level": result["trust_level"],
        "gate_action": "LEARN" if result["learn_allowed"] else "REJECT_FROM_BASELINE",
        "reason": result["reason"],
    })


@learning_bp.route("/feedback", methods=["GET", "POST"])
def feedback_route():
    if request.method == "GET":
        return jsonify({"feedback": global_feedback_manager.list_feedback(limit=200)})

    data = request.get_json(silent=True) or {}
    event_id = data.get("event_id")
    label = data.get("label")
    if not event_id or not label:
        return jsonify({"status": "ERROR", "message": "event_id and label are required"}), 400

    feature_vector = data.get("feature_vector")
    if feature_vector is None:
        feature_vector = global_learning_pipeline.get_feature_vector_for_event(event_id)

    analyst = getattr(current_user, "username", "admin") if current_user.is_authenticated else "admin"
    try:
        rec = global_feedback_manager.record_feedback(
            event_id,
            label,
            analyst_id=analyst,
            reason=data.get("reason", ""),
            feature_vector=feature_vector,
        )
        return jsonify({"status": "SUCCESS", "record": rec})
    except ValueError as exc:
        return jsonify({"status": "ERROR", "message": str(exc)}), 400


@learning_bp.route("/retrain", methods=["POST"])
def retrain_models():
    data = request.get_json(silent=True) or {}
    force = bool(data.get("force", True))
    return jsonify(global_learning_pipeline.retrain_model(force=force))


@learning_bp.route("/models", methods=["GET"])
def get_models():
    return jsonify({
        "models": global_governance_manager.list_models(),
        "pipeline": global_learning_pipeline.status_summary(),
    })
