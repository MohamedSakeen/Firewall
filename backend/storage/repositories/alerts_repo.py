"""SQLite repository for IDS alert lifecycle state."""

from __future__ import annotations

import json

from auth.db import db_connection, init_db, utc_now

VALID_ALERT_STATUSES = frozenset({"OPEN", "ACKNOWLEDGED", "RESOLVED"})


def _ensure_tables():
    with db_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='alerts_state'"
        ).fetchone()
    if row is None:
        init_db()


def save_alert(record):
    _ensure_tables()
    with db_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO alerts_state "
            "(alert_id, timestamp, src_ip, dst_ip, dst_port, protocol, attack, severity, score, rule_id, action, status, reasons_json, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                record["alert_id"],
                record.get("timestamp") or record.get("event_time") or utc_now(),
                record.get("src_ip"),
                record.get("dst_ip"),
                record.get("dst_port"),
                record.get("protocol"),
                record.get("attack"),
                record.get("severity"),
                record.get("score"),
                record.get("rule_id"),
                record.get("action"),
                record.get("status", "OPEN"),
                json.dumps(record.get("reasons", [])),
                utc_now(),
            ),
        )


def update_alert_status(alert_id, status):
    normalized = str(status or "").upper()
    if normalized not in VALID_ALERT_STATUSES:
        raise ValueError(f"status must be one of {sorted(VALID_ALERT_STATUSES)}")
    _ensure_tables()
    with db_connection() as conn:
        cur = conn.execute(
            "UPDATE alerts_state SET status = ?, updated_at = ? WHERE alert_id = ?",
            (normalized, utc_now(), alert_id),
        )
        if cur.rowcount == 0:
            return None
        row = conn.execute("SELECT * FROM alerts_state WHERE alert_id = ?", (alert_id,)).fetchone()
    return _row_to_alert(row)


def list_alerts(limit=200):
    _ensure_tables()
    with db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM alerts_state ORDER BY timestamp DESC LIMIT ?", (int(limit),)
        ).fetchall()
    return [_row_to_alert(r) for r in rows]


def _row_to_alert(row):
    item = dict(row)
    try:
        item["reasons"] = json.loads(item.pop("reasons_json", "[]"))
    except ValueError:
        item["reasons"] = []
    return item
