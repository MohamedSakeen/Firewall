"""Alerts API with lifecycle status transitions and SQLite split-role fallback."""

from __future__ import annotations

from collections import Counter

from flask import Blueprint, jsonify, request

from api.services.live_store import count_rule_entries, global_live_store
from engine.IDS.detection_pipeline import get_rule_pack_info
from engine.IDS.suppression import suppression_snapshot
from storage.repositories.alerts_repo import VALID_ALERT_STATUSES, list_alerts, update_alert_status

alert_bp = Blueprint("alerts", __name__, url_prefix="/api")


def _alerts_data(limit=2000):
    live = global_live_store.alerts_snapshot(limit=limit)
    if live:
        return list(reversed(live))
    try:
        return list_alerts(limit=limit)
    except Exception:
        return []


@alert_bp.route("/alerts")
def get_alerts():
    return jsonify(_alerts_data(limit=2000))


@alert_bp.route("/alerts/<alert_id>/status", methods=["POST"])
def set_alert_status(alert_id):
    data = request.get_json(silent=True) or {}
    status = str(data.get("status") or "").upper()
    if status not in VALID_ALERT_STATUSES:
        return jsonify({"error": f"status must be one of {sorted(VALID_ALERT_STATUSES)}"}), 400
    updated = update_alert_status(alert_id, status)
    if updated is None:
        return jsonify({"error": "alert not found"}), 404
    return jsonify({"status": "updated", "alert": updated})


@alert_bp.route("/dashboard/alerts/recent")
def get_recent_alerts():
    return jsonify(_alerts_data(limit=10))


@alert_bp.route("/alerts/detection")
def get_detection_info():
    return jsonify({
        "rule_pack": get_rule_pack_info(),
        "suppressed": suppression_snapshot(limit=100),
    })


@alert_bp.route("/dashboard/stats")
def get_dashboard_stats():
    alerts = _alerts_data(limit=2000)
    severity_counts = Counter(str(alert.get("severity", "")).upper() for alert in alerts)
    attack_counts = Counter(alert.get("attack", "Unknown") for alert in alerts)

    total_packets = global_live_store.packet_count
    if total_packets == 0:
        try:
            from storage.events import event_count

            total_packets = event_count("packet")
        except Exception:
            pass

    return jsonify({
        "totalPackets": total_packets,
        "threatsBlocked": len(global_live_store.blocks_snapshot()),
        "idsAlerts": len(alerts),
        "criticalAlerts": severity_counts.get("CRITICAL", 0),
        "activeRules": count_rule_entries(),
        "uptime": global_live_store.uptime(),
        "threatDistribution": [
            {"name": attack, "value": count}
            for attack, count in attack_counts.most_common(10)
        ],
    })
