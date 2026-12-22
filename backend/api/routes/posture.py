"""Security posture score (non-inverted, clamped) and real forensic replay endpoint."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from api.services.live_store import global_live_store
from engine.health.posture_engine import global_posture_engine
from engine.IDS.detection_pipeline import get_rule_pack_info
from engine.learning.feedback.feedback_manager import global_feedback_manager
from engine.learning.pipeline import global_learning_pipeline
from engine.models.governance import global_governance_manager
from storage.events import list_events

posture_bp = Blueprint("posture", __name__, url_prefix="/api/posture")


def _percent(numerator, denominator):
    if not denominator:
        return 0.0
    return round(max(0.0, min(100.0, numerator / denominator * 100.0)), 1)


@posture_bp.route("/score", methods=["GET"])
def get_posture_score():
    alerts = global_live_store.alerts_snapshot()
    blocks = global_live_store.blocks_snapshot()
    baselines = global_learning_pipeline.list_baselines() or global_live_store.baselines()
    models = global_governance_manager.list_models()

    # Detection score = rule-type coverage minus false-positive penalty (not alert volume!).
    pack_info = get_rule_pack_info()
    supported = len(pack_info.get("supported_rule_types") or [])
    coverage_score = _percent(supported, 9)
    feedback = global_feedback_manager.list_feedback(limit=500)
    fp_count = sum(1 for item in feedback if item.get("label") == "FALSE_POSITIVE")
    fp_penalty = _percent(fp_count, len(feedback)) * 0.4 if feedback else 0.0
    detection_score = round(max(0.0, min(100.0, coverage_score - fp_penalty)), 1)

    learning_score = _percent(
        sum(1 for baseline in baselines if baseline.get("status") == "STABLE_READY"),
        len(baselines),
    )
    high_alerts = [
        a for a in alerts if str(a.get("severity") or "").upper() in {"HIGH", "CRITICAL"}
    ]
    response_score = 100.0 if not high_alerts else _percent(len(blocks), len(high_alerts))

    alert_scores = [
        float(a.get("threat_score") or a.get("score") or 0)
        for a in alerts
        if isinstance(a.get("threat_score") or a.get("score"), (int, float))
    ]
    asset_risk_score = round(max(0.0, 100.0 - max(alert_scores, default=0.0)), 1)
    model_health = _percent(
        sum(1 for m in models if m.get("status") in {"VALIDATED", "PRODUCTION"}),
        len(models),
    )

    return jsonify(global_posture_engine.calculate_posture_score(
        detection_score=detection_score,
        learning_score=learning_score,
        response_score=response_score,
        asset_risk_score=asset_risk_score,
        model_health=model_health,
    ))


@posture_bp.route("/replay", methods=["POST"])
def run_replay_scenario():
    data = request.get_json(silent=True) or {}
    scenario = data.get("scenario")
    if not scenario:
        return jsonify({"error": "scenario is required"}), 400

    limit = min(500, max(1, int(data.get("limit", 100))))
    events = data.get("events")
    if not isinstance(events, list):
        try:
            stored = list_events(limit=limit, event_type="packet")
            events = [row.get("details") for row in stored if isinstance(row.get("details"), dict)]
        except Exception:
            events = []

    if not events:
        return jsonify({"status": "NOT_RUN", "reason": "No replay dataset available", "scenario": scenario})

    from engine.IDS.detection_pipeline import run_detection_pipeline

    replayed_alerts = []
    for pkt in events:
        if not isinstance(pkt, dict):
            continue
        emitted = run_detection_pipeline(pkt, alert_factory=lambda *a, **kw: {
            "attack": a[0], "severity": a[1], "src_ip": a[2], "score": a[3], "rule_id": kw.get("rule_id"),
        })
        replayed_alerts.extend(emitted)

    return jsonify({
        "status": "COMPLETED",
        "scenario": scenario,
        "packets_replayed": len(events),
        "alerts_triggered": len(replayed_alerts),
        "alerts": replayed_alerts[:50],
    })
