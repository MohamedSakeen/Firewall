"""Heuristic auth brute-force detector (connection attempts + optional log hook)."""

from __future__ import annotations

from engine.IDS.results import DetectionResult
from engine.IDS.tracker import add_events, get_recent_events

AUTH_DETECTOR_KEY = "auth:connection_attempt_heuristic"
AUTH_LOG_DETECTOR_KEY = "auth:log_failure"


def _is_syn_only(flags) -> bool:
    if flags is None or isinstance(flags, bool):
        return False
    if isinstance(flags, int):
        return flags == 0x02
    return str(flags).strip().upper() in {"S", "SYN", "2", "0X02"}


def evaluate_auth_brute_force(packet, rule, now=None):
    """Detect repeated new TCP connection attempts (SYN) to rule['target_port'].

    Encrypted SSH/RDP/FTPS payloads cannot be inspected by passive sniffing;
    this detector therefore flags rapid connection-attempt bursts as a heuristic
    signal. For verified credential failures, use ``evaluate_auth_failure_event``.
    """
    threshold = int(rule["threshold"])
    window = int(rule["time_window"])
    src_ip = packet.get("src_ip") if isinstance(packet, dict) else None
    proto = str(packet.get("protocol") or "").upper() if isinstance(packet, dict) else ""
    dst_port = packet.get("dst_port") if isinstance(packet, dict) else None
    target_port = rule.get("target_port")
    is_attempt = (
        src_ip is not None
        and proto == "TCP"
        and target_port is not None
        and dst_port is not None
        and int(dst_port) == int(target_port)
        and _is_syn_only(packet.get("tcp_flags"))
    )
    observed = 0
    if is_attempt:
        key = f"{src_ip}:auth:{int(target_port)}"
        add_events(key, {"port": int(target_port), "heuristic": True}, timestamp=now)
        observed = len(get_recent_events(key, window, now=now))
    return DetectionResult(
        matched=observed >= threshold,
        detector=AUTH_DETECTOR_KEY,
        rule_id=rule["id"],
        observed=observed,
        threshold=threshold,
        window_seconds=window,
    )


def evaluate_auth_failure_event(src_ip, service, rule, now=None):
    """Count explicit authentication failure log events for a source/service."""
    threshold = int(rule["threshold"])
    window = int(rule["time_window"])
    observed = 0
    if src_ip and service:
        key = f"{src_ip}:auth_fail:{str(service).upper()}"
        add_events(key, {"service": str(service).upper()}, timestamp=now)
        observed = len(get_recent_events(key, window, now=now))
    return DetectionResult(
        matched=observed >= threshold,
        detector=AUTH_LOG_DETECTOR_KEY,
        rule_id=rule["id"],
        observed=observed,
        threshold=threshold,
        window_seconds=window,
    )
