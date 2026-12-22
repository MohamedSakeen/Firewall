"""Dynamic, CIDR/direction/protocol-aware firewall policy backed by SQLite."""

from __future__ import annotations

import ipaddress
import json
import logging
import os
import tempfile
import threading
import uuid
from pathlib import Path

from engine.firewall.enforcers import FirewallRuleSpec, apply_os_rule, remove_os_rule

logger = logging.getLogger(__name__)
RULES_JSON_PATH = Path(__file__).resolve().parents[1] / "rules" / "firewall" / "rules.json"

VALID_PROTOCOLS = frozenset({"ANY", "TCP", "UDP", "ICMP"})
VALID_DIRECTIONS = frozenset({"IN", "OUT", "BOTH"})
VALID_ACTIONS = frozenset({"ALLOW", "BLOCK"})


def _parse_network(src: str):
    if not src or src.upper() == "ANY":
        return None
    try:
        return ipaddress.ip_network(src, strict=False)
    except ValueError:
        return None


def _atomic_write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


class FirewallPolicyService:
    """Thread-safe dynamic policy evaluator with atomic reload and optional OS sync."""

    def __init__(self, persist=True, rules_json_path: Path | None = None):
        self._lock = threading.RLock()
        self._persist = persist
        self._rules_json_path = Path(rules_json_path) if rules_json_path else RULES_JSON_PATH
        self._rules: list[dict] = []
        self._compiled: list[tuple[dict, ipaddress.IPv4Network | ipaddress.IPv6Network | None]] = []
        self._loaded = False

    def _compile(self, rules: list[dict]):
        compiled = []
        for rule in rules:
            if not rule.get("enabled", True):
                continue
            compiled.append((rule, _parse_network(rule.get("src", "ANY"))))
        return compiled

    def _sync_rules_json(self):
        blocked_ips = []
        blocked_ports = []
        for rule in self._rules:
            if not rule.get("enabled", True) or rule.get("action", "BLOCK").upper() != "BLOCK":
                continue
            src = rule.get("src")
            if src and src != "ANY" and src not in blocked_ips:
                blocked_ips.append(src)
            port = rule.get("port")
            if port is not None and port not in blocked_ports:
                blocked_ports.append(int(port))
        try:
            _atomic_write_json(
                self._rules_json_path,
                {"blocked_ips": blocked_ips, "blocked_ports": blocked_ports},
            )
        except OSError:
            logger.warning("could not mirror firewall rules to rules.json")

    def reload(self) -> list[dict]:
        loaded: list[dict] = []
        if self._persist:
            try:
                from storage.repositories.rules_repo import list_firewall_rules, upsert_firewall_rule

                loaded = list_firewall_rules()
                if not loaded and self._rules_json_path.is_file():
                    raw = json.loads(self._rules_json_path.read_text(encoding="utf-8"))
                    for ip in raw.get("blocked_ips", []):
                        entry = {
                            "rule_id": f"SEED-IP-{ip}",
                            "src": str(ip),
                            "port": None,
                            "protocol": "ANY",
                            "direction": "IN",
                            "action": "BLOCK",
                            "enabled": True,
                            "enforce_os": False,
                            "description": "Seeded from rules.json",
                        }
                        upsert_firewall_rule(entry)
                    for port in raw.get("blocked_ports", []):
                        entry = {
                            "rule_id": f"SEED-PORT-{int(port)}",
                            "src": "ANY",
                            "port": int(port),
                            "protocol": "ANY",
                            "direction": "IN",
                            "action": "BLOCK",
                            "enabled": True,
                            "enforce_os": False,
                            "description": "Seeded from rules.json",
                        }
                        upsert_firewall_rule(entry)
                    loaded = list_firewall_rules()
            except Exception:
                logger.debug("DB firewall rules unavailable; falling back to rules.json")
                loaded = []

        if not loaded and not self._persist and self._rules_json_path.is_file():
            try:
                raw = json.loads(self._rules_json_path.read_text(encoding="utf-8"))
                for ip in raw.get("blocked_ips", []):
                    loaded.append({
                        "rule_id": f"JSON-IP-{ip}", "src": str(ip), "port": None,
                        "protocol": "ANY", "direction": "IN", "action": "BLOCK", "enabled": True, "enforce_os": False,
                    })
                for port in raw.get("blocked_ports", []):
                    loaded.append({
                        "rule_id": f"JSON-PORT-{int(port)}", "src": "ANY", "port": int(port),
                        "protocol": "ANY", "direction": "IN", "action": "BLOCK", "enabled": True, "enforce_os": False,
                    })
            except (OSError, ValueError):
                loaded = []

        with self._lock:
            self._rules = loaded
            self._compiled = self._compile(loaded)
            self._loaded = True
            return list(self._rules)

    def ensure_loaded(self):
        with self._lock:
            if not self._loaded:
                self.reload()

    def list_rules(self) -> list[dict]:
        self.ensure_loaded()
        with self._lock:
            return [dict(r) for r in self._rules]

    def legacy_view(self) -> dict:
        rules = self.list_rules()
        blocked_ips = []
        blocked_ports = []
        for rule in rules:
            if not rule.get("enabled", True) or rule.get("action") != "BLOCK":
                continue
            if rule.get("src") and rule["src"] != "ANY" and rule["src"] not in blocked_ips:
                blocked_ips.append(rule["src"])
            if rule.get("port") is not None and int(rule["port"]) not in blocked_ports:
                blocked_ports.append(int(rule["port"]))
        return {"blocked_ips": blocked_ips, "blocked_ports": blocked_ports, "rules": rules}

    def add_rule(
        self,
        *,
        src="ANY",
        port=None,
        protocol="ANY",
        direction="IN",
        action="BLOCK",
        enabled=True,
        enforce_os=False,
        description="",
        rule_id=None,
        runner=None,
    ) -> dict:
        self.ensure_loaded()
        norm_src = "ANY" if not src or str(src).strip().upper() == "ANY" else str(src).strip()
        if norm_src != "ANY":
            net = ipaddress.ip_network(norm_src, strict=False)
            norm_src = str(net.network_address) if net.prefixlen == net.max_prefixlen else str(net)
        norm_proto = str(protocol or "ANY").upper()
        norm_dir = str(direction or "IN").upper()
        norm_action = str(action or "BLOCK").upper()
        if norm_proto not in VALID_PROTOCOLS:
            raise ValueError(f"invalid protocol: {protocol}")
        if norm_dir not in VALID_DIRECTIONS:
            raise ValueError(f"invalid direction: {direction}")
        if norm_action not in VALID_ACTIONS:
            raise ValueError(f"invalid action: {action}")
        norm_port = None
        if port is not None and str(port).strip().upper() != "ANY" and str(port).strip() != "":
            norm_port = int(port)
            if not 1 <= norm_port <= 65535:
                raise ValueError("port must be between 1 and 65535")
        if norm_src == "ANY" and norm_port is None:
            raise ValueError("at least one of src or port must be specified (cannot both be ANY)")

        entry = {
            "rule_id": rule_id or f"FW-{uuid.uuid4().hex[:8].upper()}",
            "src": norm_src,
            "port": norm_port,
            "protocol": norm_proto,
            "direction": norm_dir,
            "action": norm_action,
            "enabled": bool(enabled),
            "enforce_os": bool(enforce_os),
            "description": str(description or "")[:200],
        }
        os_result = None
        if entry["enforce_os"] and entry["enabled"]:
            spec = FirewallRuleSpec(
                name=f"ValaiAran_{entry['rule_id']}",
                remote_ip=None if norm_src == "ANY" else norm_src,
                port=norm_port,
                protocol=norm_proto,
                direction=norm_dir,
                action=norm_action,
            )
            os_result = apply_os_rule(spec, runner=runner)

        with self._lock:
            self._rules = [r for r in self._rules if r["rule_id"] != entry["rule_id"]] + [entry]
            self._compiled = self._compile(self._rules)
            if self._persist:
                try:
                    from storage.repositories.rules_repo import upsert_firewall_rule

                    upsert_firewall_rule(entry)
                except Exception:
                    logger.warning("could not persist firewall rule %s", entry["rule_id"])
            self._sync_rules_json()

        return {"rule": entry, "os_enforcement": os_result}

    def delete_rule(self, *, rule_id=None, src=None, port=None, runner=None) -> int:
        self.ensure_loaded()
        removed_rules = []
        with self._lock:
            kept = []
            for rule in self._rules:
                matches = False
                if rule_id and rule["rule_id"] == rule_id:
                    matches = True
                elif not rule_id:
                    src_match = src is None or rule.get("src") == str(src)
                    port_match = port is None or rule.get("port") == int(port)
                    if src_match and port_match and (src is not None or port is not None):
                        matches = True
                if matches:
                    removed_rules.append(rule)
                else:
                    kept.append(rule)
            self._rules = kept
            self._compiled = self._compile(self._rules)

        for rule in removed_rules:
            if rule.get("enforce_os"):
                spec = FirewallRuleSpec(
                    name=f"ValaiAran_{rule['rule_id']}",
                    remote_ip=None if rule.get("src") in (None, "ANY") else rule["src"],
                    port=rule.get("port"),
                    protocol=rule.get("protocol", "ANY"),
                    direction=rule.get("direction", "IN"),
                    action=rule.get("action", "BLOCK"),
                )
                remove_os_rule(spec, runner=runner)
            if self._persist:
                try:
                    from storage.repositories.rules_repo import delete_firewall_rule

                    delete_firewall_rule(rule["rule_id"])
                except Exception:
                    logger.warning("could not delete persisted firewall rule %s", rule["rule_id"])

        if removed_rules:
            self._sync_rules_json()
        return len(removed_rules)

    def evaluate(self, src_ip=None, dst_port=None, protocol=None, direction="IN") -> str:
        """Evaluate a packet against active dynamic rules (CIDR, port, proto, direction)."""
        self.ensure_loaded()
        try:
            addr = ipaddress.ip_address(src_ip) if src_ip else None
        except ValueError:
            addr = None
        proto = str(protocol or "").upper() if protocol else None
        direction_upper = str(direction or "IN").upper()

        with self._lock:
            for rule, network in self._compiled:
                rule_dir = rule.get("direction", "IN").upper()
                if rule_dir != "BOTH" and direction_upper not in ("BOTH", rule_dir):
                    continue
                rule_proto = rule.get("protocol", "ANY").upper()
                if rule_proto != "ANY" and proto and rule_proto != proto:
                    continue
                if network is not None:
                    if addr is None or addr not in network:
                        continue
                rule_port = rule.get("port")
                if rule_port is not None:
                    if dst_port is None or int(dst_port) != int(rule_port):
                        continue
                if rule.get("action", "BLOCK").upper() == "ALLOW":
                    return "ALLOWED"
                if network is not None:
                    return "Blocked IP Address"
                return "Blocked Port"
        return "ALLOWED"


global_firewall_policy = FirewallPolicyService()
