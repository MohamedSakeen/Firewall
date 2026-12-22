"""Volumetric flood IDS detectors: syn_flood, udp_flood, icmp_flood, http_flood."""

from __future__ import annotations

from scapy.layers.inet import TCP

from engine.IDS.results import DetectionResult
from engine.IDS.tracker import add_events, get_recent_events

SYN_FLAG = 0x02
SYN_DETECTOR_KEY = "flood:tcp_syn"
UDP_DETECTOR_KEY = "flood:udp_packets"
ICMP_DETECTOR_KEY = "flood:icmp_echo"
HTTP_DETECTOR_KEY = "flood:http_requests"
HTTP_PORTS = frozenset({80, 443, 8000, 8080, 8443})
ICMP_ECHO_REQUEST = 8
ICMPV6_ECHO_REQUEST = 128


def _is_syn_only(flags) -> bool:
    if flags is None or isinstance(flags, bool):
        return False
    if isinstance(flags, int):
        return flags == SYN_FLAG
    return str(flags).strip().upper() in {"S", "SYN", "2", "0X02"}


def _raw_syn(raw_packet) -> bool:
    if raw_packet is None:
        return False
    try:
        return raw_packet.haslayer(TCP) and _is_syn_only(raw_packet[TCP].flags)
    except (AttributeError, KeyError, TypeError):
        return False


def _count(key, window, now, metadata):
    add_events(key, metadata, timestamp=now)
    return len(get_recent_events(key, window, now=now))


def evaluate_syn_flood(packet, rule, raw_packet=None, now=None):
    threshold = int(rule["threshold"])
    window = int(rule["time_window"])
    src_ip = packet.get("src_ip") if isinstance(packet, dict) else None
    is_syn = (
        isinstance(packet, dict)
        and str(packet.get("protocol") or "").upper() == "TCP"
        and _is_syn_only(packet.get("tcp_flags"))
    ) or (not (isinstance(packet, dict) and packet.get("tcp_flags")) and _raw_syn(raw_packet))
    observed = _count(f"{src_ip}:syn", window, now, {"syn": True}) if (src_ip and is_syn) else 0
    return DetectionResult(
        matched=observed >= threshold,
        detector=SYN_DETECTOR_KEY,
        rule_id=rule["id"],
        observed=observed,
        threshold=threshold,
        window_seconds=window,
    )


def evaluate_udp_flood(packet, rule, now=None):
    threshold = int(rule["threshold"])
    window = int(rule["time_window"])
    src_ip = packet.get("src_ip") if isinstance(packet, dict) else None
    is_udp = isinstance(packet, dict) and str(packet.get("protocol") or "").upper() == "UDP"
    observed = _count(f"{src_ip}:udp", window, now, {"udp": True}) if (src_ip and is_udp) else 0
    return DetectionResult(
        matched=observed >= threshold,
        detector=UDP_DETECTOR_KEY,
        rule_id=rule["id"],
        observed=observed,
        threshold=threshold,
        window_seconds=window,
    )


def evaluate_icmp_flood(packet, rule, now=None):
    threshold = int(rule["threshold"])
    window = int(rule["time_window"])
    src_ip = packet.get("src_ip") if isinstance(packet, dict) else None
    proto = str(packet.get("protocol") or "").upper() if isinstance(packet, dict) else ""
    icmp_type = packet.get("icmp_type") if isinstance(packet, dict) else None
    is_echo = (
        (proto == "ICMP" and (icmp_type is None or int(icmp_type) == ICMP_ECHO_REQUEST))
        or (proto == "ICMPV6" and (icmp_type is None or int(icmp_type) == ICMPV6_ECHO_REQUEST))
    )
    observed = _count(f"{src_ip}:icmp", window, now, {"icmp": True}) if (src_ip and is_echo) else 0
    return DetectionResult(
        matched=observed >= threshold,
        detector=ICMP_DETECTOR_KEY,
        rule_id=rule["id"],
        observed=observed,
        threshold=threshold,
        window_seconds=window,
    )


def evaluate_http_flood(packet, rule, now=None):
    """Detect HTTP request floods via HTTP method hint or target web port."""
    threshold = int(rule["threshold"])
    window = int(rule["time_window"])
    src_ip = packet.get("src_ip") if isinstance(packet, dict) else None
    proto = str(packet.get("protocol") or "").upper() if isinstance(packet, dict) else ""
    dst_port = packet.get("dst_port") if isinstance(packet, dict) else None
    http_method = packet.get("http_method") if isinstance(packet, dict) else None
    is_http = proto == "TCP" and (
        bool(http_method)
        or (dst_port is not None and int(dst_port) in HTTP_PORTS and _is_syn_only(packet.get("tcp_flags")))
    )
    observed = _count(f"{src_ip}:http", window, now, {"method": http_method or "SYN"}) if (src_ip and is_http) else 0
    return DetectionResult(
        matched=observed >= threshold,
        detector=HTTP_DETECTOR_KEY,
        rule_id=rule["id"],
        observed=observed,
        threshold=threshold,
        window_seconds=window,
    )
