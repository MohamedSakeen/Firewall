"""Modular per-packet pipeline orchestrator linking all defense subsystems."""

from __future__ import annotations

import logging

from api.services import live_store as live_store_mod
from engine.deception.honeypot_manager import global_deception_manager
from engine.firewall import engine as firewall_mod
from engine.flow import flow_tracker as flow_mod
from engine.flow import window_aggregator as window_mod
from engine.IDS import detection_pipeline as detection_mod
from engine.intelligence.assets import asset_manager as asset_mod
from engine.intelligence.correlation import event_correlator as correlation_mod
from engine.IPS import ban_tracker as ban_mod
from engine.IPS.ips_pipeline import process_ips_action
from engine.learning.pipeline import global_learning_pipeline
from engine.packet import packet_normalizer as normalizer_mod
from engine.pipeline.event_sink import EventSink, global_event_sink
from engine.response.shadow.shadow_evaluator import global_shadow_evaluator
from engine.scoring import score_engine as score_mod
from engine.scoring import threat_tracker as tracker_mod
from ops import alerts as ops_alerts
from ops import metrics as ops_metrics
from storage.repositories.alerts_repo import save_alert as persist_alert_state
from storage.repositories.state_repo import upsert_asset

logger = logging.getLogger(__name__)


def _register_observed_asset(ip: str | None, direction: str) -> None:
    if not ip or ip in asset_mod.global_asset_manager.assets:
        return
    asset = asset_mod.global_asset_manager.register_asset(
        ip,
        hostname="",
        role="OBSERVED_ENDPOINT",
        criticality="UNKNOWN",
        segment="LOCAL" if direction in ("RX", "INTERNAL", "TX") else "REMOTE",
        owner="UNKNOWN",
    )
    if asset:
        try:
            upsert_asset(asset)
        except Exception:
            logger.debug("could not persist observed asset %s", ip)


class PacketProcessor:
    """Evaluates normalized packets across firewall, IDS, deception, shadow, and ML."""

    def __init__(self, event_sink: EventSink | None = None, *, persist_state: bool = True):
        self.event_sink = event_sink or global_event_sink
        self.persist_state = persist_state
        global_learning_pipeline.event_callback = self._on_learning_event

    def _on_learning_event(self, topic: str, payload: dict) -> None:
        self.event_sink.broadcast(topic, payload)
        if topic == "anomaly.detected" and isinstance(payload, dict):
            live_store_mod.global_live_store.record_security_event(payload)
            self.event_sink.broadcast("security_event", payload)
            self.event_sink.enqueue_event("security_event", payload)

    def process_scapy_packet(self, packet) -> dict | None:
        normalized = normalizer_mod.normalize_packet(packet)
        if not normalized.get("src_ip") or not normalized.get("dst_ip"):
            return None
        try:
            normalized["size"] = len(bytes(packet))
            normalized["payload_size"] = len(bytes(packet.payload))
        except Exception:
            normalized["size"] = 0
            normalized["payload_size"] = 0
        return self.process_normalized(normalized, raw_packet=packet)

    def process_normalized(self, normalized: dict, raw_packet=None) -> dict | None:
        src_ip = normalized.get("src_ip")
        dst_ip = normalized.get("dst_ip")
        if not src_ip or not dst_ip:
            return None

        ops_metrics.increment("packets")
        direction = live_store_mod.packet_direction(src_ip, dst_ip)
        _register_observed_asset(src_ip, direction)
        _register_observed_asset(dst_ip, direction)

        # 1. Flow tracking + sliding window sampling
        flow = flow_mod.global_flow_tracker.process_packet(normalized)
        flow_dict = flow.to_dict() if flow is not None else None
        if flow_dict is not None:
            window_mod.global_window_aggregator.add_flow_sample(flow_dict)

        # 2. Live firewall policy check (dynamic rules, CIDR, protocol, direction)
        try:
            firewall_result = firewall_mod.check_packet(
                src_ip,
                normalized.get("dst_port"),
                protocol=normalized.get("protocol"),
                direction=direction if direction in ("IN", "OUT") else "IN",
            )
        except TypeError:
            firewall_result = firewall_mod.check_packet(src_ip, normalized.get("dst_port"))

        # 3. IDS detection across all 9 rule types
        alerts = detection_mod.run_detection_pipeline(normalized, raw_packet)
        is_malicious = bool(alerts)

        # 4. Shadow rule evaluation (non-blocking hit counting)
        global_shadow_evaluator.evaluate_packet(normalized, is_legitimate=not is_malicious)

        # 5. Honeypot / deception check
        decoy_evt, decoy_hit = global_deception_manager.evaluate_interaction(
            source_ip=src_ip,
            destination_ip=dst_ip,
            destination_port=normalized.get("dst_port"),
            confidence=0.95,
            threat_score=90,
        )
        if decoy_hit and decoy_evt is not None:
            is_malicious = True
            alerts.append({
                "attack": f"Honeypot Interaction ({decoy_evt.get('decoy_type')})",
                "severity": "critical",
                "src_ip": src_ip,
                "score": 90,
                "detector": "deception:honeypot",
                "rule_id": "DEC-HONEYPOT",
                "reasons": [],
            })
            process_ips_action(src_ip, "critical", reason="Honeypot decoy interaction")

        # 6. Live adaptive ML / baseline / drift pipeline
        # Score flows on close or periodic checkpoints — never on every raw packet.
        if flow_dict is not None:
            flow_pkts = int(flow_dict.get("packet_count") or 0)
            should_sample = (
                flow_dict.get("state") == "CLOSED"
                or flow_pkts == 5
                or (flow_pkts > 0 and flow_pkts % 25 == 0)
                or is_malicious
            )
            if should_sample:
                ban = ban_mod.get_ban(src_ip)
                global_learning_pipeline.process_flow(
                    flow_dict,
                    is_quarantined=ban is not None,
                    is_known_malicious=is_malicious,
                    is_active_incident=src_ip in correlation_mod.global_event_correlator.active_incidents,
                )

        # 7. Telemetry recording & batched persistence
        threat_events = tracker_mod.get_threat_event(src_ip)
        score = score_mod.calculate_threat_score(threat_events) if threat_events else 0
        entry = live_store_mod.global_live_store.record_packet(
            normalized, normalized.get("size", 0), firewall_result, score
        )
        self.event_sink.maybe_broadcast_packet(entry)
        self.event_sink.enqueue_event("packet", {
            "src_ip": src_ip,
            "dst_ip": dst_ip,
            "src_port": normalized.get("src_port"),
            "dst_port": normalized.get("dst_port"),
            "protocol": normalized.get("protocol"),
            "size": normalized.get("size", 0),
            "direction": direction,
            "decision": firewall_result,
            "score": score,
        })

        # 8. Alert persistence, correlation, and broadcasts
        for alert in alerts:
            ops_metrics.increment("alerts")
            ban = ban_mod.get_ban(src_ip)
            action = "BLOCK" if ban else "ALERT"
            record, event = live_store_mod.global_live_store.record_alert(
                alert,
                destination_ip=dst_ip,
                destination_port=normalized.get("dst_port"),
                protocol=normalized.get("protocol"),
                action=action,
            )
            record["status"] = "OPEN"
            if self.persist_state:
                try:
                    persist_alert_state(record)
                except Exception:
                    logger.debug("could not persist alert state %s", record.get("alert_id"))

            severity = str(record.get("severity") or "").upper()
            if severity in {"HIGH", "CRITICAL"}:
                try:
                    ops_alerts.queue_alert(
                        "critical" if severity == "CRITICAL" else "high",
                        "IDS alert",
                        f"severity={severity}",
                    )
                except Exception:
                    pass

            incident = correlation_mod.global_event_correlator.process_alert(record)
            self.event_sink.broadcast("alert", record)
            self.event_sink.broadcast("security_event", event)
            self.event_sink.enqueue_event("alert", {
                "alert_id": record.get("alert_id"),
                "src_ip": src_ip,
                "dst_ip": dst_ip,
                "attack": record.get("attack"),
                "severity": record.get("severity"),
                "score": record.get("score"),
                "action": action,
                "status": "OPEN",
            })
            self.event_sink.enqueue_event("security_event", {
                "event_id": event.get("event_id"),
                "event_type": event.get("event_type"),
                "src_ip": event.get("source_ip"),
                "dst_ip": event.get("destination_ip"),
                "severity": event.get("severity"),
                "threat_score": event.get("threat_score"),
            })
            if incident is not None:
                incident_data = incident.to_dict()
                self.event_sink.broadcast("incident", incident_data)
                self.event_sink.enqueue_event("incident", {
                    "incident_id": incident_data.get("incident_id"),
                    "src_ip": incident_data.get("attacker_ip"),
                    "status": incident_data.get("status"),
                    "severity": incident_data.get("severity"),
                    "threat_score": incident_data.get("threat_score"),
                })

        return {
            "entry": entry,
            "decision": firewall_result,
            "alerts": alerts,
            "score": score,
        }
