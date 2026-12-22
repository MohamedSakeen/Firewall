"""SQLite repository for active bans and pending IPS approval requests."""

from __future__ import annotations

import logging

from auth.db import db_connection, init_db, utc_now

logger = logging.getLogger(__name__)


def _ensure_tables():
    with db_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='active_bans'"
        ).fetchone()
    if row is None:
        init_db()


def upsert_ban(ip, reason, duration, start_time, source="manual", rule_name="", action_id="", blocked_at=None):
    _ensure_tables()
    expires_at = float(start_time) + float(duration)
    with db_connection() as conn:
        conn.execute(
            "INSERT INTO active_bans "
            "(ip, reason, duration, start_time, expires_at, source, rule_name, action_id, blocked_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(ip) DO UPDATE SET "
            "reason=excluded.reason, duration=excluded.duration, start_time=excluded.start_time, "
            "expires_at=excluded.expires_at, source=excluded.source, rule_name=excluded.rule_name, "
            "action_id=excluded.action_id, blocked_at=excluded.blocked_at",
            (ip, str(reason or "")[:200], float(duration), float(start_time), expires_at,
             str(source or "manual")[:32], str(rule_name or "")[:128], str(action_id or "")[:128],
             blocked_at or utc_now()),
        )


def delete_ban(ip):
    _ensure_tables()
    with db_connection() as conn:
        conn.execute("DELETE FROM active_bans WHERE ip = ?", (ip,))


def get_ban(ip):
    _ensure_tables()
    with db_connection() as conn:
        row = conn.execute("SELECT * FROM active_bans WHERE ip = ?", (ip,)).fetchone()
    return dict(row) if row else None


def list_bans():
    _ensure_tables()
    with db_connection() as conn:
        rows = conn.execute("SELECT * FROM active_bans ORDER BY start_time DESC").fetchall()
    return [dict(r) for r in rows]


def save_pending_approval(record):
    _ensure_tables()
    with db_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO pending_approvals "
            "(action_id, ip, action, duration, severity, reason, risk, mode, actor, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                record["action_id"],
                record["ip"],
                record["action"],
                float(record.get("duration") or 0),
                record.get("severity"),
                str(record.get("reason") or "")[:200],
                str(record.get("risk") or "LOW"),
                str(record.get("mode") or "approval"),
                str(record.get("actor") or "system"),
                str(record.get("status") or "PENDING_APPROVAL"),
                record.get("created_at") or utc_now(),
            ),
        )


def get_pending_approval(action_id):
    _ensure_tables()
    with db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM pending_approvals WHERE action_id = ?", (action_id,)
        ).fetchone()
    return dict(row) if row else None


def list_pending_approvals():
    _ensure_tables()
    with db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM pending_approvals ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def delete_pending_approval(action_id):
    _ensure_tables()
    with db_connection() as conn:
        conn.execute("DELETE FROM pending_approvals WHERE action_id = ?", (action_id,))
