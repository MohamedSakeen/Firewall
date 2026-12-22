"""Cross-platform OS firewall blocker facade backed by enforcers adapters."""

from __future__ import annotations

import ipaddress
import logging
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from engine.firewall.enforcers import (
    FirewallRuleSpec,
    apply_os_rule,
    normalize_ip_or_cidr,
    remove_os_rule,
)

LOG_DIR = Path(__file__).resolve().parent.parent.parent / "logs"
BLOCKED_IPS: set[str] = set()
RULE_PREFIX = "Block_"

logger = logging.getLogger(__name__)


def normalize_ip(value):
    if isinstance(value, bool) or not isinstance(value, str):
        return None
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def rule_name(ip):
    return f"{RULE_PREFIX}{ip}"


def log_block(ip):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with (LOG_DIR / "blocked.log").open("a", encoding="utf-8") as handle:
        handle.write(f"{datetime.now()} - Blocked IP: {ip}\n")


def log_unblock(ip):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with (LOG_DIR / "blocked.log").open("a", encoding="utf-8") as handle:
        handle.write(f"{datetime.now()} - Unblocked IP: {ip}\n")


def block_ip(ip, runner=None, direction="IN", port=None, protocol="ANY"):
    runner = runner if runner is not None else subprocess.run
    address = normalize_ip(ip)
    if not address:
        return {"ok": False, "platform": sys.platform, "message": "invalid IP address"}

    if address in BLOCKED_IPS and direction == "IN" and port is None:
        return {
            "ok": True,
            "platform": sys.platform,
            "message": "already blocked",
            "enforced": True,
            "rule": rule_name(address),
        }

    spec = FirewallRuleSpec(
        name=rule_name(address),
        remote_ip=address,
        port=port,
        protocol=protocol,
        direction=direction,
        action="BLOCK",
    )
    result = apply_os_rule(spec, runner=runner, platform=sys.platform, os_mod=os, shutil_mod=shutil)
    if not result.get("ok"):
        return result

    BLOCKED_IPS.add(address)
    try:
        log_block(address)
    except OSError:
        logger.warning("could not write block log")
    return result


def unblock_ip(ip, runner=None, direction="IN", port=None, protocol="ANY"):
    runner = runner if runner is not None else subprocess.run
    address = normalize_ip(ip)
    if not address:
        return {"ok": False, "platform": sys.platform, "message": "invalid IP address"}

    BLOCKED_IPS.discard(address)
    spec = FirewallRuleSpec(
        name=rule_name(address),
        remote_ip=address,
        port=port,
        protocol=protocol,
        direction=direction,
        action="BLOCK",
    )
    result = remove_os_rule(spec, runner=runner, platform=sys.platform, os_mod=os, shutil_mod=shutil)
    if not result.get("ok"):
        return result

    try:
        log_unblock(address)
    except OSError:
        logger.warning("could not write unblock log")
    return result


def sync_blocked_ips_from_db():
    """Hydrate in-memory BLOCKED_IPS set from SQLite active_bans on startup."""
    try:
        from storage.repositories.bans_repo import list_bans

        for ban in list_bans():
            if ban.get("ip"):
                BLOCKED_IPS.add(ban["ip"])
    except Exception:
        logger.debug("could not hydrate BLOCKED_IPS from database")


__all__ = [
    "BLOCKED_IPS",
    "RULE_PREFIX",
    "block_ip",
    "normalize_ip",
    "normalize_ip_or_cidr",
    "rule_name",
    "sync_blocked_ips_from_db",
    "unblock_ip",
]
