"""Registry mapping all 9 validated IDS rule types to modular evaluators."""

from __future__ import annotations

from .auth import evaluate_auth_brute_force, evaluate_auth_failure_event
from .flood import (
    evaluate_http_flood,
    evaluate_icmp_flood,
    evaluate_syn_flood,
    evaluate_udp_flood,
)
from .recon import (
    evaluate_port_scan,
    evaluate_smb_enum,
    evaluate_stealth_scan,
    evaluate_udp_scan,
)

SUPPORTED_RULE_TYPES = frozenset({
    "port_scan",
    "udp_scan",
    "stealth_scan",
    "smb_enum",
    "syn_flood",
    "udp_flood",
    "icmp_flood",
    "http_flood",
    "auth_brute_force",
})


def evaluate_rule(rule, packet, raw_packet=None, now=None):
    rule_type = rule["type"]
    if rule_type == "port_scan":
        return evaluate_port_scan(packet, rule, now=now)
    if rule_type == "udp_scan":
        return evaluate_udp_scan(packet, rule, now=now)
    if rule_type == "stealth_scan":
        return evaluate_stealth_scan(packet, rule, raw_packet=raw_packet, now=now)
    if rule_type == "smb_enum":
        return evaluate_smb_enum(packet, rule, now=now)
    if rule_type == "syn_flood":
        return evaluate_syn_flood(packet, rule, raw_packet=raw_packet, now=now)
    if rule_type == "udp_flood":
        return evaluate_udp_flood(packet, rule, now=now)
    if rule_type == "icmp_flood":
        return evaluate_icmp_flood(packet, rule, now=now)
    if rule_type == "http_flood":
        return evaluate_http_flood(packet, rule, now=now)
    if rule_type == "auth_brute_force":
        return evaluate_auth_brute_force(packet, rule, now=now)
    return None


__all__ = ["SUPPORTED_RULE_TYPES", "evaluate_rule", "evaluate_auth_failure_event"]
