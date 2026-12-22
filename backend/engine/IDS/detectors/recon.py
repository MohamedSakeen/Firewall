"""Reconnaissance IDS detectors: port_scan, udp_scan, stealth_scan, smb_enum."""

from __future__ import annotations

from engine.IDS.results import DetectionResult
from engine.IDS.tracker import add_events, get_recent_events

PORT_SCAN_KEY = "scan:tcp_ports"
UDP_SCAN_KEY = "scan:udp_ports"
STEALTH_SCAN_KEY = "scan:tcp_syn_stealth"
SMB_ENUM_KEY = "recon:smb_enum"
SMB_PORT = 445


def _is_syn_only(flags) -> bool:
    if flags is None or isinstance(flags, bool):
        return False
    if isinstance(flags, int):
        return flags == 0x02
    return str(flags).strip().upper() in {"S", "SYN", "2", "0X02"}


def _parse_port(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        port = int(value)
    except (TypeError, ValueError):
        return None
    return port if 0 <= port <= 65535 else None


def evaluate_port_scan(packet, rule, now=None):
    threshold = int(rule["threshold"])
    window = int(rule["time_window"])
    src_ip = packet.get("src_ip") if isinstance(packet, dict) else None
    proto = str(packet.get("protocol") or "").upper() if isinstance(packet, dict) else ""
    port = _parse_port(packet.get("dst_port")) if (not proto or proto == "TCP") else None
    observed = 0
    if src_ip and port is not None:
        key = f"{src_ip}:tcp_scan"
        add_events(key, {"port": port}, timestamp=now)
        recent = get_recent_events(key, window, now=now)
        observed = len({e["data"].get("port") for e in recent})
    return DetectionResult(
        matched=observed >= threshold,
        detector=PORT_SCAN_KEY,
        rule_id=rule["id"],
        observed=observed,
        threshold=threshold,
        window_seconds=window,
    )


def evaluate_udp_scan(packet, rule, now=None):
    threshold = int(rule["threshold"])
    window = int(rule["time_window"])
    src_ip = packet.get("src_ip") if isinstance(packet, dict) else None
    proto = str(packet.get("protocol") or "").upper() if isinstance(packet, dict) else ""
    port = _parse_port(packet.get("dst_port")) if proto == "UDP" else None
    observed = 0
    if src_ip and port is not None:
        key = f"{src_ip}:udp_scan"
        add_events(key, {"port": port}, timestamp=now)
        recent = get_recent_events(key, window, now=now)
        observed = len({e["data"].get("port") for e in recent})
    return DetectionResult(
        matched=observed >= threshold,
        detector=UDP_SCAN_KEY,
        rule_id=rule["id"],
        observed=observed,
        threshold=threshold,
        window_seconds=window,
    )


def evaluate_stealth_scan(packet, rule, raw_packet=None, now=None):
    """Detect half-open SYN probes across distinct destination ports."""
    threshold = int(rule["threshold"])
    window = int(rule["time_window"])
    src_ip = packet.get("src_ip") if isinstance(packet, dict) else None
    proto = str(packet.get("protocol") or "").upper() if isinstance(packet, dict) else ""
    flags = packet.get("tcp_flags") if isinstance(packet, dict) else None
    port = _parse_port(packet.get("dst_port"))
    is_syn = proto == "TCP" and _is_syn_only(flags)
    observed = 0
    if src_ip and is_syn and port is not None:
        key = f"{src_ip}:stealth_scan"
        add_events(key, {"port": port}, timestamp=now)
        recent = get_recent_events(key, window, now=now)
        observed = len({e["data"].get("port") for e in recent})
    return DetectionResult(
        matched=observed >= threshold,
        detector=STEALTH_SCAN_KEY,
        rule_id=rule["id"],
        observed=observed,
        threshold=threshold,
        window_seconds=window,
    )


def evaluate_smb_enum(packet, rule, now=None):
    """Detect rapid TCP connection probes targeting SMB port 445."""
    threshold = int(rule["threshold"])
    window = int(rule["time_window"])
    src_ip = packet.get("src_ip") if isinstance(packet, dict) else None
    proto = str(packet.get("protocol") or "").upper() if isinstance(packet, dict) else ""
    port = _parse_port(packet.get("dst_port"))
    target_port = int(rule.get("target_port") or SMB_PORT)
    observed = 0
    if src_ip and proto == "TCP" and port == target_port:
        key = f"{src_ip}:smb_enum:{target_port}"
        add_events(key, {"port": port}, timestamp=now)
        observed = len(get_recent_events(key, window, now=now))
    return DetectionResult(
        matched=observed >= threshold,
        detector=SMB_ENUM_KEY,
        rule_id=rule["id"],
        observed=observed,
        threshold=threshold,
        window_seconds=window,
    )
