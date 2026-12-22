"""Rule-driven IDS pipeline supporting all 9 rule types with hot-reload."""

from __future__ import annotations

import threading
from datetime import datetime

from .alert_manager import create_alert
from .dedupe import default_deduplicator
from .detectors import SUPPORTED_RULE_TYPES, evaluate_rule
from .explanations import reason_for_result, sanitize_reasons, suppressed_reason
from .suppression import load_suppression_config, record_suppression_event
from engine.rules.ids_pack import load_ids_rules

# Loading happens at import time: malformed or tampered rule packs fail fast.
_state_lock = threading.RLock()
IDS_RULE_PACK = load_ids_rules()
IDS_SUPPRESSION = load_suppression_config()


def reload_rule_pack(directory=None, manifest_path=None):
    """Atomically reload the validated, checksummed IDS rule pack in memory."""
    global IDS_RULE_PACK
    new_pack = load_ids_rules(directory=directory, manifest_path=manifest_path)
    with _state_lock:
        IDS_RULE_PACK = new_pack
    return new_pack


def reload_suppression(path=None):
    """Atomically reload suppression allow-list config in memory."""
    global IDS_SUPPRESSION
    new_cfg = load_suppression_config(path=path)
    with _state_lock:
        IDS_SUPPRESSION = new_cfg
    return new_cfg


def get_rule_pack_info():
    """Small metadata object for operator APIs."""
    with _state_lock:
        pack = IDS_RULE_PACK
    return {
        "pack_version": pack.version,
        "schema_version": pack.schema_version,
        "rule_count": len(pack.rules),
        "supported_rule_types": sorted(SUPPORTED_RULE_TYPES),
        "rule_ids": list(pack.rule_ids),
    }


def _evaluate(rule, packet, raw_packet, now):
    return evaluate_rule(rule, packet, raw_packet=raw_packet, now=now)


def run_detection_pipeline(
    packet,
    raw_packet=None,
    *,
    now=None,
    pack=None,
    suppression=None,
    alert_factory=None,
    deduplicator=None,
    include_suppressed=False,
):
    """Evaluate one packet against all 9 supported IDS rule types."""
    if not isinstance(packet, dict):
        return []
    src_ip = packet.get("src_ip")
    if not src_ip:
        return []

    with _state_lock:
        active_pack = pack if pack is not None else IDS_RULE_PACK
        active_suppression = suppression if suppression is not None else IDS_SUPPRESSION

    emit_alert = alert_factory if alert_factory is not None else create_alert
    active_deduplicator = deduplicator if deduplicator is not None else default_deduplicator

    alerts = []
    suppressed = []
    for rule in active_pack.rules:
        if rule["type"] not in SUPPORTED_RULE_TYPES:
            continue
        result = _evaluate(rule, packet, raw_packet, now)
        if result is None or not result.matched:
            continue

        if not active_deduplicator.should_emit(
            (src_ip, rule["id"]), rule["time_window"], now=now
        ):
            continue

        reason = reason_for_result(result)
        decision = active_suppression.decide(src_ip, rule["id"])
        if decision is not None:
            record_suppression_event(src_ip, rule["id"], result.detector, decision.reason)
            if include_suppressed:
                suppressed.append({
                    "timestamp": str(datetime.now()) if now is None else str(now),
                    "attack": rule["name"],
                    "severity": rule["severity"],
                    "src_ip": src_ip,
                    "score": rule["score"],
                    "rule_id": rule["id"],
                    "detector": result.detector,
                    "suppressed": True,
                    "reasons": sanitize_reasons([
                        suppressed_reason(reason, decision.reason)
                    ]),
                })
            continue

        if alert_factory is None:
            alerts.append(emit_alert(
                rule["name"],
                rule["severity"],
                src_ip,
                rule["score"],
                reasons=[reason],
                rule_id=rule["id"],
                recommended_action=rule.get("action"),
                detector=result.detector,
            ))
        else:
            alerts.append(emit_alert(
                rule["name"],
                rule["severity"],
                src_ip,
                rule["score"],
                reasons=[reason],
                rule_id=rule["id"],
            ))

    if include_suppressed:
        return alerts + suppressed
    return alerts
