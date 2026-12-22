"""Packet normalization supporting IPv4, IPv6, TCP, UDP, and ICMP/ICMPv6."""

from __future__ import annotations

from scapy.layers.inet import ICMP, IP, TCP, UDP
from scapy.layers.inet6 import ICMPv6EchoRequest, IPv6
from scapy.packet import Raw

HTTP_METHODS = (b"GET ", b"POST ", b"HEAD ", b"PUT ", b"DELETE ", b"OPTIONS ", b"PATCH ")


def _extract_http_method(packet) -> str | None:
    try:
        if packet.haslayer(Raw):
            payload = bytes(packet[Raw].load)[:16]
            for method in HTTP_METHODS:
                if payload.startswith(method):
                    return method.decode("ascii").strip()
    except Exception:
        return None
    return None


def normalize_packet(packet):
    """Extract normalized Layer 3/4 metadata dictionary from a Scapy packet."""
    normalized = {
        "src_ip": None,
        "dst_ip": None,
        "ip_version": None,
        "protocol": None,
        "src_port": None,
        "dst_port": None,
        "tcp_flags": None,
        "icmp_type": None,
        "http_method": None,
    }

    if IP in packet:
        normalized["src_ip"] = packet[IP].src
        normalized["dst_ip"] = packet[IP].dst
        normalized["ip_version"] = 4
    elif IPv6 in packet:
        normalized["src_ip"] = packet[IPv6].src
        normalized["dst_ip"] = packet[IPv6].dst
        normalized["ip_version"] = 6
    else:
        return normalized

    if TCP in packet:
        normalized["protocol"] = "TCP"
        normalized["src_port"] = int(packet[TCP].sport)
        normalized["dst_port"] = int(packet[TCP].dport)
        normalized["tcp_flags"] = str(packet[TCP].flags)
        normalized["http_method"] = _extract_http_method(packet)
    elif UDP in packet:
        normalized["protocol"] = "UDP"
        normalized["src_port"] = int(packet[UDP].sport)
        normalized["dst_port"] = int(packet[UDP].dport)
    elif ICMP in packet:
        normalized["protocol"] = "ICMP"
        normalized["icmp_type"] = int(packet[ICMP].type)
    elif ICMPv6EchoRequest in packet:
        normalized["protocol"] = "ICMPV6"
        normalized["icmp_type"] = int(packet[ICMPv6EchoRequest].type)

    return normalized
