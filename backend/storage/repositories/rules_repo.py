"""SQLite repository for dynamic firewall rules and shadow rules."""

from __future__ import annotations

import json
import time

from auth.db import db_connection, init_db, utc_now


def _ensure_tables():
    with db_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='firewall_rules'"
        ).fetchone()
    if row is None:
        init_db()


def upsert_firewall_rule(rule):
    _ensure_tables()
    now = utc_now()
    with db_connection() as conn:
        conn.execute(
            "INSERT INTO firewall_rules "
            "(rule_id, src, port, protocol, direction, action, enabled, enforce_os, description, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(rule_id) DO UPDATE SET "
            "src=excluded.src, port=excluded.port, protocol=excluded.protocol, "
            "direction=excluded.direction, action=excluded.action, enabled=excluded.enabled, "
            "enforce_os=excluded.enforce_os, description=excluded.description, updated_at=excluded.updated_at",
            (
                rule["rule_id"],
                rule.get("src") or "ANY",
                rule.get("port"),
                (rule.get("protocol") or "ANY").upper(),
                (rule.get("direction") or "IN").upper(),
                (rule.get("action") or "BLOCK").upper(),
                1 if rule.get("enabled", True) else 0,
                1 if rule.get("enforce_os", False) else 0,
                str(rule.get("description") or "")[:200],
                rule.get("created_at") or now,
                now,
            ),
        )


def delete_firewall_rule(rule_id):
    _ensure_tables()
    with db_connection() as conn:
        cur = conn.execute("DELETE FROM firewall_rules WHERE rule_id = ?", (rule_id,))
        return cur.rowcount > 0


def list_firewall_rules():
    _ensure_tables()
    with db_connection() as conn:
        rows = conn.execute("SELECT * FROM firewall_rules ORDER BY id ASC").fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["enabled"] = bool(item["enabled"])
        item["enforce_os"] = bool(item["enforce_os"])
        result.append(item)
    return result


def upsert_shadow_rule(rule):
    _ensure_tables()
    now = time.time()
    with db_connection() as conn:
        conn.execute(
            "INSERT INTO shadow_rules "
            "(rule_id, target_ip, target_port, action, mode, lifecycle_state, matches, legitimate_matches, created_at, updated_at, history_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(rule_id) DO UPDATE SET "
            "target_ip=excluded.target_ip, target_port=excluded.target_port, action=excluded.action, "
            "mode=excluded.mode, lifecycle_state=excluded.lifecycle_state, matches=excluded.matches, "
            "legitimate_matches=excluded.legitimate_matches, updated_at=excluded.updated_at, history_json=excluded.history_json",
            (
                rule["rule_id"],
                rule["target_ip"],
                rule.get("target_port"),
                rule.get("action", "BLOCK"),
                rule.get("mode", "SHADOW"),
                rule.get("lifecycle_state", "SHADOW"),
                int(rule.get("matches", 0)),
                int(rule.get("legitimate_matches", 0)),
                float(rule.get("created_at", now)),
                float(rule.get("updated_at", now)),
                json.dumps(rule.get("history", [])[-50:]),
            ),
        )


def list_shadow_rules():
    _ensure_tables()
    with db_connection() as conn:
        rows = conn.execute("SELECT * FROM shadow_rules ORDER BY created_at DESC").fetchall()
    out = []
    for row in rows:
        item = dict(row)
        try:
            item["history"] = json.loads(item.pop("history_json", "[]"))
        except ValueError:
            item["history"] = []
        out.append(item)
    return out
