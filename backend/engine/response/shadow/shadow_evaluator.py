"""Persistent shadow rule evaluator that scores live packets and promotes cleanly."""

from __future__ import annotations

import logging
import threading
import time

logger = logging.getLogger(__name__)


class ShadowRuleEvaluator:
    """Evaluates candidate firewall rules in SHADOW mode without blocking traffic."""

    def __init__(self, persist=True):
        self._lock = threading.RLock()
        self._persist = persist
        self.shadow_rules = {}
        if self._persist:
            self._hydrate()

    def _hydrate(self):
        try:
            from storage.repositories.rules_repo import list_shadow_rules

            with self._lock:
                for row in list_shadow_rules():
                    self.shadow_rules[row["rule_id"]] = row
        except Exception:
            logger.debug("shadow rules DB hydration skipped")

    def _save(self, rule):
        if not self._persist:
            return
        try:
            from storage.repositories.rules_repo import upsert_shadow_rule

            upsert_shadow_rule(rule)
        except Exception:
            logger.debug("could not persist shadow rule %s", rule.get("rule_id"))

    def add_shadow_rule(self, rule_id, target_ip, target_port=None, action="BLOCK"):
        now = time.time()
        rule = {
            "rule_id": rule_id,
            "target_ip": target_ip,
            "target_port": target_port,
            "action": action,
            "mode": "SHADOW",
            "lifecycle_state": "SHADOW",
            "matches": 0,
            "legitimate_matches": 0,
            "created_at": now,
            "updated_at": now,
            "history": [f"{time.strftime('%Y-%m-%d %H:%M:%S')}: Created in SHADOW mode"],
        }
        with self._lock:
            self.shadow_rules[rule_id] = rule
        self._save(rule)
        return rule

    def evaluate_packet(self, packet, is_legitimate=True):
        if not isinstance(packet, dict):
            return []
        matches = []
        with self._lock:
            for rule in self.shadow_rules.values():
                if rule["mode"] != "SHADOW":
                    continue
                ip_match = (
                    packet.get("src_ip") == rule["target_ip"]
                    or packet.get("dst_ip") == rule["target_ip"]
                )
                port = rule.get("target_port")
                port_match = (
                    not port
                    or packet.get("src_port") == port
                    or packet.get("dst_port") == port
                )
                if ip_match and port_match:
                    rule["matches"] += 1
                    if is_legitimate:
                        rule["legitimate_matches"] += 1
                    rule["updated_at"] = time.time()
                    matches.append(dict(rule))
                    self._save(rule)
        return matches

    def promote_to_active(self, rule_id, *, apply_to_policy=True):
        with self._lock:
            rule = self.shadow_rules.get(rule_id)
            if rule is None:
                return False
            rule["mode"] = "ACTIVE"
            rule["lifecycle_state"] = "ACTIVE"
            rule["updated_at"] = time.time()
            rule["history"].append(f"{time.strftime('%Y-%m-%d %H:%M:%S')}: Promoted to ACTIVE mode")
            snapshot = dict(rule)
        self._save(snapshot)

        if apply_to_policy:
            try:
                from engine.firewall.policy_service import global_firewall_policy

                action = "BLOCK" if snapshot.get("action") in ("BLOCK", "RATE_LIMIT") else "ALLOW"
                global_firewall_policy.add_rule(
                    rule_id=f"SHD-{rule_id}",
                    src=snapshot.get("target_ip") or "ANY",
                    port=snapshot.get("target_port"),
                    protocol="ANY",
                    direction="IN",
                    action=action,
                    enabled=True,
                    enforce_os=False,
                    description=f"Promoted from shadow rule {rule_id}",
                )
            except Exception:
                logger.warning("could not install promoted shadow rule %s into policy", rule_id)
        return True

    def reject_rule(self, rule_id, reason="High false-positive rate"):
        with self._lock:
            rule = self.shadow_rules.get(rule_id)
            if rule is None:
                return False
            rule["mode"] = "REJECTED"
            rule["lifecycle_state"] = "REJECTED"
            rule["updated_at"] = time.time()
            rule["history"].append(f"{time.strftime('%Y-%m-%d %H:%M:%S')}: Rejected ({reason})")
            snapshot = dict(rule)
        self._save(snapshot)
        return True

    def list_rules(self):
        with self._lock:
            return [dict(r) for r in self.shadow_rules.values()]


global_shadow_evaluator = ShadowRuleEvaluator()
