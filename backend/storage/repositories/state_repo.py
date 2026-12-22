"""SQLite repositories for assets, relationships, incidents, and learning state."""

from __future__ import annotations

import json
import time

from auth.db import db_connection, init_db, utc_now


def _ensure_tables():
    with db_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='model_registry'"
        ).fetchone()
    if row is None:
        init_db()


def upsert_asset(asset):
    _ensure_tables()
    with db_connection() as conn:
        conn.execute(
            "INSERT INTO assets (ip, hostname, role, criticality, segment, owner, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(ip) DO UPDATE SET "
            "hostname=excluded.hostname, role=excluded.role, criticality=excluded.criticality, "
            "segment=excluded.segment, owner=excluded.owner, updated_at=excluded.updated_at",
            (
                asset["ip"],
                asset.get("hostname", ""),
                asset.get("role", "OBSERVED_ENDPOINT"),
                asset.get("criticality", "UNKNOWN"),
                asset.get("segment", "LOCAL"),
                asset.get("owner", "UNKNOWN"),
                utc_now(),
            ),
        )


def list_assets():
    _ensure_tables()
    with db_connection() as conn:
        rows = conn.execute("SELECT * FROM assets ORDER BY ip ASC").fetchall()
    return [dict(r) for r in rows]


def upsert_incident(incident_dict):
    _ensure_tables()
    with db_connection() as conn:
        conn.execute(
            "INSERT INTO incidents "
            "(incident_id, attacker_ip, current_stage, status, severity, threat_score, updated_at, payload_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(incident_id) DO UPDATE SET "
            "current_stage=excluded.current_stage, status=excluded.status, severity=excluded.severity, "
            "threat_score=excluded.threat_score, updated_at=excluded.updated_at, payload_json=excluded.payload_json",
            (
                incident_dict["incident_id"],
                incident_dict.get("attacker_ip", ""),
                incident_dict.get("current_stage"),
                incident_dict.get("status", "ACTIVE"),
                incident_dict.get("severity"),
                float(incident_dict.get("threat_score") or 0),
                float(incident_dict.get("updated_at") or time.time()),
                json.dumps(incident_dict),
            ),
        )


def list_incidents(limit=200):
    _ensure_tables()
    with db_connection() as conn:
        rows = conn.execute(
            "SELECT payload_json FROM incidents ORDER BY updated_at DESC LIMIT ?", (int(limit),)
        ).fetchall()
    out = []
    for row in rows:
        try:
            out.append(json.loads(row["payload_json"]))
        except ValueError:
            continue
    return out


def save_feedback(record):
    _ensure_tables()
    with db_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO feedback_journal "
            "(feedback_id, event_id, analyst_id, label, reason, feature_vector_json, timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                record["feedback_id"],
                record["event_id"],
                record.get("analyst_id", "admin"),
                record["label"],
                str(record.get("reason") or "")[:256],
                json.dumps(record.get("feature_vector")) if record.get("feature_vector") else None,
                float(record.get("timestamp") or time.time()),
            ),
        )


def list_feedback(limit=500):
    _ensure_tables()
    with db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM feedback_journal ORDER BY timestamp DESC LIMIT ?", (int(limit),)
        ).fetchall()
    out = []
    for row in rows:
        item = dict(row)
        raw = item.pop("feature_vector_json", None)
        try:
            item["feature_vector"] = json.loads(raw) if raw else None
        except ValueError:
            item["feature_vector"] = None
        out.append(item)
    return out


def save_drift_event(event):
    _ensure_tables()
    with db_connection() as conn:
        conn.execute(
            "INSERT INTO drift_events "
            "(asset_ip, drift_type, metric, score, details, status, action_required, detected_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                event.get("asset_ip", ""),
                event.get("drift_type", "CONCEPT_DRIFT"),
                event.get("metric", ""),
                float(event["score"]) if event.get("score") is not None else None,
                str(event.get("details") or "")[:256],
                event.get("status", "OBSERVED"),
                event.get("action_required", "REVIEW_ASSET_BASELINE"),
                float(event.get("detected_at") or time.time()),
            ),
        )


def list_drift_events(limit=200):
    _ensure_tables()
    with db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM drift_events ORDER BY detected_at DESC LIMIT ?", (int(limit),)
        ).fetchall()
    return [dict(r) for r in rows]


def upsert_model_record(info):
    _ensure_tables()
    now = time.time()
    with db_connection() as conn:
        conn.execute(
            "INSERT INTO model_registry "
            "(model_id, name, version, dataset_version, status, artifact_path, validation_metrics_json, registered_at, last_promoted, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(model_id) DO UPDATE SET "
            "status=excluded.status, artifact_path=excluded.artifact_path, "
            "validation_metrics_json=excluded.validation_metrics_json, "
            "last_promoted=excluded.last_promoted, updated_at=excluded.updated_at",
            (
                info["model_id"],
                info.get("name", info["model_id"]),
                info.get("version"),
                info.get("dataset_version"),
                info.get("status", "UNKNOWN"),
                info.get("artifact_path"),
                json.dumps(info.get("validation_metrics") or {}),
                float(info.get("registered_at") or now),
                info.get("last_promoted"),
                now,
            ),
        )


def list_model_records():
    _ensure_tables()
    with db_connection() as conn:
        rows = conn.execute("SELECT * FROM model_registry ORDER BY updated_at DESC").fetchall()
    out = []
    for row in rows:
        item = dict(row)
        try:
            item["validation_metrics"] = json.loads(item.pop("validation_metrics_json", "{}"))
        except ValueError:
            item["validation_metrics"] = {}
        out.append(item)
    return out
