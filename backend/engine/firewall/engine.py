"""Dynamic firewall check entrypoint backed by FirewallPolicyService."""

from __future__ import annotations

from engine.firewall.policy_service import global_firewall_policy


def reload_rules():
    return global_firewall_policy.reload()


def check_packet(src_ip, dst_port, protocol=None, direction="IN"):
    return global_firewall_policy.evaluate(
        src_ip=src_ip,
        dst_port=dst_port,
        protocol=protocol,
        direction=direction,
    )
