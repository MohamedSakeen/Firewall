"""Shared rule specification and interface for OS firewall enforcers."""

from __future__ import annotations

import ipaddress
import subprocess
from dataclasses import dataclass

COMMAND_TIMEOUT = 15
VALID_DIRECTIONS = frozenset({"IN", "OUT", "BOTH"})
VALID_PROTOCOLS = frozenset({"TCP", "UDP", "ICMP", "ANY"})
VALID_ACTIONS = frozenset({"ALLOW", "BLOCK"})


def normalize_ip_or_cidr(value) -> str | None:
    if isinstance(value, bool) or not isinstance(value, str):
        return None
    text = value.strip()
    if not text or text.upper() == "ANY":
        return None
    try:
        return str(ipaddress.ip_address(text))
    except ValueError:
        try:
            network = ipaddress.ip_network(text, strict=False)
            if network.prefixlen == 0:
                return None
            return str(network)
        except ValueError:
            return None


@dataclass(frozen=True)
class FirewallRuleSpec:
    name: str
    remote_ip: str | None = None
    port: int | None = None
    protocol: str = "ANY"
    direction: str = "IN"
    action: str = "BLOCK"


def run_command(args: list[str], runner=None):
    exec_fn = runner if runner is not None else subprocess.run
    try:
        return exec_fn(
            args,
            shell=False,
            timeout=COMMAND_TIMEOUT,
            capture_output=True,
            text=True,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def succeeded(completed) -> bool:
    return completed is not None and getattr(completed, "returncode", None) == 0


def result_dict(ok: bool, message: str, platform: str, **extra) -> dict:
    payload = {"ok": bool(ok), "platform": platform, "message": message}
    payload.update(extra)
    return payload
