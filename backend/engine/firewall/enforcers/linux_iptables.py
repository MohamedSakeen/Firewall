"""Linux iptables / ip6tables adapter supporting inbound, outbound, CIDR, and ports."""

from __future__ import annotations

import ipaddress
import os
import shutil

from .base import FirewallRuleSpec, result_dict, run_command, succeeded


def _is_ipv6(value: str | None) -> bool:
    if not value:
        return False
    try:
        return ipaddress.ip_network(value, strict=False).version == 6
    except ValueError:
        return False


def _availability(binary: str, *, os_mod=None, shutil_mod=None) -> tuple[bool, str]:
    sh = shutil_mod if shutil_mod is not None else shutil
    os_m = os_mod if os_mod is not None else os
    if sh.which(binary) is None:
        return False, f"{binary} is not installed"
    if hasattr(os_m, "geteuid") and os_m.geteuid() != 0:
        return False, f"{binary} changes require root privileges"
    return True, ""


def _build_rule_args(spec: FirewallRuleSpec, chain: str, op: str) -> list[str]:
    binary = "ip6tables" if _is_ipv6(spec.remote_ip) else "iptables"
    args = [binary, op, chain]
    if spec.remote_ip:
        args.extend(["-s" if chain == "INPUT" else "-d", spec.remote_ip])
    proto = spec.protocol.upper()
    if proto in {"TCP", "UDP", "ICMP"}:
        args.extend(["-p", "icmpv6" if (binary == "ip6tables" and proto == "ICMP") else proto.lower()])
    if spec.port is not None and proto in {"TCP", "UDP"}:
        args.extend(["--dport", str(int(spec.port))])
    target = "ACCEPT" if spec.action.upper() == "ALLOW" else "DROP"
    args.extend(["-j", target])
    return args


def _chains_for(direction: str) -> tuple[str, ...]:
    upper = direction.upper()
    if upper == "OUT":
        return ("OUTPUT",)
    if upper == "BOTH":
        return ("INPUT", "OUTPUT")
    return ("INPUT",)


def apply_rule(spec: FirewallRuleSpec, runner=None, *, platform="linux", os_mod=None, shutil_mod=None) -> dict:
    binary = "ip6tables" if _is_ipv6(spec.remote_ip) else "iptables"
    available, reason = _availability(binary, os_mod=os_mod, shutil_mod=shutil_mod)
    if not available:
        return result_dict(False, reason, platform, enforced=False)

    for chain in _chains_for(spec.direction):
        if not succeeded(run_command(_build_rule_args(spec, chain, "-I"), runner=runner)):
            return result_dict(False, "OS firewall rule could not be added", platform, enforced=False)
    return result_dict(True, "blocked", platform, enforced=True, rule=spec.name)


def remove_rule(spec: FirewallRuleSpec, runner=None, *, platform="linux", os_mod=None, shutil_mod=None) -> dict:
    binary = "ip6tables" if _is_ipv6(spec.remote_ip) else "iptables"
    available, reason = _availability(binary, os_mod=os_mod, shutil_mod=shutil_mod)
    if not available:
        return result_dict(False, reason, platform, state_removed=True)

    ok_all = True
    for chain in _chains_for(spec.direction):
        if not succeeded(run_command(_build_rule_args(spec, chain, "-D"), runner=runner)):
            ok_all = False
    if not ok_all:
        return result_dict(False, "OS firewall rule could not be removed", platform, state_removed=True)
    return result_dict(True, "unblocked", platform, state_removed=True, rule=spec.name)
