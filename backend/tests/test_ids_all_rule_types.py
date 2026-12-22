"""Verify all 9 IDS rule types and IPv6/ICMP normalization work end-to-end."""

from scapy.layers.inet import ICMP, IP, TCP, UDP
from scapy.layers.inet6 import ICMPv6EchoRequest, IPv6
from scapy.packet import Raw

from engine.IDS.detection_pipeline import SUPPORTED_RULE_TYPES, run_detection_pipeline
from engine.IDS.detectors import evaluate_auth_failure_event
from engine.IDS.tracker import clear_events
from engine.packet.packet_normalizer import normalize_packet


def _pack_for(rule):
    from engine.rules.ids_pack import RulePack

    return RulePack(version="1.0.0", schema_version=1, rules=(rule,), source="<test>")


def _noop_alert(attack, severity, src_ip, score, reasons=None, rule_id=None, **kwargs):
    return {
        "attack": attack,
        "severity": severity,
        "src_ip": src_ip,
        "score": score,
        "rule_id": rule_id,
        "reasons": reasons,
        "detector": kwargs.get("detector"),
    }


def _dedupe():
    from engine.IDS.dedupe import AlertDeduplicator

    return AlertDeduplicator()


def test_all_nine_rule_types_registered():
    assert SUPPORTED_RULE_TYPES == {
        "port_scan", "udp_scan", "stealth_scan", "smb_enum",
        "syn_flood", "udp_flood", "icmp_flood", "http_flood", "auth_brute_force",
    }


def test_normalizer_handles_ipv6_icmp_and_http_method():
    v4_icmp = normalize_packet(IP(src="10.0.0.1", dst="10.0.0.2") / ICMP(type=8))
    assert v4_icmp["protocol"] == "ICMP"
    assert v4_icmp["icmp_type"] == 8
    assert v4_icmp["ip_version"] == 4

    v6_icmp = normalize_packet(IPv6(src="2001:db8::1", dst="2001:db8::2") / ICMPv6EchoRequest())
    assert v6_icmp["protocol"] == "ICMPV6"
    assert v6_icmp["ip_version"] == 6

    http = normalize_packet(IP(src="10.0.0.1", dst="10.0.0.2") / TCP(sport=50000, dport=80, flags="PA") / Raw(b"GET / HTTP/1.1\r\n"))
    assert http["http_method"] == "GET"


def test_udp_scan_stealth_scan_and_smb_enum():
    clear_events()
    dedupe = _dedupe()

    udp_rule = {"id": "T-UDP", "name": "UDP Scan", "type": "udp_scan", "threshold": 3, "time_window": 10, "severity": "medium", "score": 30, "action": "alert"}
    alerts = []
    for port in (53, 123, 161):
        alerts.extend(run_detection_pipeline({"src_ip": "198.51.100.1", "protocol": "UDP", "dst_port": port}, now=100, pack=_pack_for(udp_rule), alert_factory=_noop_alert, deduplicator=dedupe))
    assert len(alerts) == 1 and alerts[0]["rule_id"] == "T-UDP"

    stealth_rule = {"id": "T-STL", "name": "Stealth Scan", "type": "stealth_scan", "threshold": 3, "time_window": 10, "severity": "high", "score": 60, "action": "temporary_block"}
    alerts = []
    for port in (22, 80, 443):
        alerts.extend(run_detection_pipeline({"src_ip": "198.51.100.2", "protocol": "TCP", "tcp_flags": "S", "dst_port": port}, now=100, pack=_pack_for(stealth_rule), alert_factory=_noop_alert, deduplicator=dedupe))
    assert len(alerts) == 1 and alerts[0]["rule_id"] == "T-STL"

    smb_rule = {"id": "T-SMB", "name": "SMB Enum", "type": "smb_enum", "threshold": 2, "time_window": 10, "severity": "medium", "score": 40, "action": "alert"}
    alerts = []
    for _ in range(2):
        alerts.extend(run_detection_pipeline({"src_ip": "198.51.100.3", "protocol": "TCP", "dst_port": 445}, now=100, pack=_pack_for(smb_rule), alert_factory=_noop_alert, deduplicator=dedupe))
    assert len(alerts) == 1 and alerts[0]["rule_id"] == "T-SMB"


def test_icmp_flood_http_flood_and_auth_brute_force():
    clear_events()
    dedupe = _dedupe()

    icmp_rule = {"id": "T-ICMP", "name": "ICMP Flood", "type": "icmp_flood", "threshold": 3, "time_window": 5, "severity": "high", "score": 65, "action": "rate_limit"}
    alerts = []
    for _ in range(3):
        alerts.extend(run_detection_pipeline({"src_ip": "198.51.100.4", "protocol": "ICMP", "icmp_type": 8}, now=200, pack=_pack_for(icmp_rule), alert_factory=_noop_alert, deduplicator=dedupe))
    assert len(alerts) == 1 and alerts[0]["rule_id"] == "T-ICMP"

    http_rule = {"id": "T-HTTP", "name": "HTTP Flood", "type": "http_flood", "threshold": 2, "time_window": 5, "severity": "critical", "score": 90, "action": "quarantine"}
    alerts = []
    for _ in range(2):
        alerts.extend(run_detection_pipeline({"src_ip": "198.51.100.5", "protocol": "TCP", "dst_port": 80, "http_method": "GET"}, now=200, pack=_pack_for(http_rule), alert_factory=_noop_alert, deduplicator=dedupe))
    assert len(alerts) == 1 and alerts[0]["rule_id"] == "T-HTTP"

    auth_rule = {"id": "T-AUTH", "name": "SSH Brute Force", "type": "auth_brute_force", "target_port": 22, "threshold": 3, "time_window": 60, "severity": "high", "score": 65, "action": "temporary_block"}
    alerts = []
    for _ in range(3):
        alerts.extend(run_detection_pipeline({"src_ip": "198.51.100.6", "protocol": "TCP", "dst_port": 22, "tcp_flags": "S"}, now=200, pack=_pack_for(auth_rule), alert_factory=_noop_alert, deduplicator=dedupe))
    assert len(alerts) == 1 and alerts[0]["reasons"][0]["rule"] == "auth:connection_attempt_heuristic"

    # Log-fed auth failure hook also works
    res = evaluate_auth_failure_event("198.51.100.7", "SSH", auth_rule, now=200)
    assert res.matched is False
    evaluate_auth_failure_event("198.51.100.7", "SSH", auth_rule, now=201)
    res = evaluate_auth_failure_event("198.51.100.7", "SSH", auth_rule, now=202)
    assert res.matched is True
