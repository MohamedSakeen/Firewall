"""Structured alert creation with thread-safe file logging and IPS dispatch."""

from __future__ import annotations

import json
import logging
import threading
from datetime import datetime
from pathlib import Path

from .explanations import sanitize_reasons
from engine.IPS.ips_pipeline import process_ips_action
from engine.scoring.correlation_engine import correlate_events
from engine.scoring.score_engine import calculate_threat_score
from engine.scoring.severity_engine import determine_severity
from engine.scoring.threat_tracker import add_threat_event, get_threat_event

logger = logging.getLogger(__name__)
LOG_DIR = Path(__file__).resolve().parent.parent.parent / "logs"
_log_lock = threading.Lock()


def _write_alert_line(alert):
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with _log_lock:
            with (LOG_DIR / "alerts.json").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(alert) + "\n")
    except OSError:
        logger.warning("could not append alert to alerts.json")


def create_alert(
    attack_type,
    severity,
    src_ip,
    score,
    reasons=None,
    rule_id=None,
    *,
    recommended_action=None,
    detector=None,
    dispatch_ips=True,
):
    """Build an alert record, update threat score/correlation, and optionally invoke IPS."""
    alert = {
        "timestamp": str(datetime.now()),
        "attack": attack_type,
        "severity": severity,
        "src_ip": src_ip,
        "score": score,
        "rule_id": rule_id,
        "reasons": sanitize_reasons(reasons),
    }
    if recommended_action:
        alert["recommended_action"] = recommended_action
    if detector:
        alert["detector"] = detector

    _write_alert_line(alert)

    add_threat_event(src_ip, attack_type, score)
    events = get_threat_event(src_ip)
    total_score = calculate_threat_score(events)
    escalated_severity = determine_severity(total_score)
    correlated_attacks = correlate_events(events)

    alert["escalated_severity"] = escalated_severity
    alert["total_threat_score"] = total_score
    if correlated_attacks:
        alert["correlated_attacks"] = [item.get("name") for item in correlated_attacks]

    if dispatch_ips:
        process_ips_action(src_ip, escalated_severity)

    logger.info("alert=%s src=%s severity=%s score=%s", attack_type, src_ip, escalated_severity, total_score)
    return alert
