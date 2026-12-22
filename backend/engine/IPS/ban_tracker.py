"""SQLite-backed ban tracker so temporary bans survive restarts and share across roles."""

from __future__ import annotations

import logging
import threading
from collections import defaultdict
from time import time

logger = logging.getLogger(__name__)
banned_ips = defaultdict(dict)
_lock = threading.RLock()


def hydrate_from_db():
    try:
        from storage.repositories.bans_repo import list_bans

        with _lock:
            for row in list_bans():
                banned_ips[row["ip"]] = {
                    "start_time": row["start_time"],
                    "duration": row["duration"],
                    "reason": row["reason"],
                    "source": row.get("source", "manual"),
                }
    except Exception:
        logger.debug("could not hydrate banned_ips from DB")


def add_ban(ip, duration, reason, source="manual"):
    start = time()
    with _lock:
        banned_ips[ip] = {
            "start_time": start,
            "duration": duration,
            "reason": reason,
            "source": source,
        }
    try:
        from storage.repositories.bans_repo import upsert_ban

        upsert_ban(ip, reason, duration, start, source=source)
    except Exception:
        logger.debug("could not persist ban for %s", ip)


def get_ban(ip):
    with _lock:
        ban = banned_ips.get(ip)
        if ban is not None:
            return dict(ban)
    try:
        from storage.repositories.bans_repo import get_ban as db_get_ban

        row = db_get_ban(ip)
        if row:
            return {
                "start_time": row["start_time"],
                "duration": row["duration"],
                "reason": row["reason"],
                "source": row.get("source", "manual"),
            }
    except Exception:
        pass
    return None


def remove_ban(ip):
    with _lock:
        banned_ips.pop(ip, None)
    try:
        from storage.repositories.bans_repo import delete_ban

        delete_ban(ip)
    except Exception:
        logger.debug("could not delete persisted ban for %s", ip)


def is_expired(ip, now=None):
    ban = get_ban(ip)
    if not ban:
        return False
    try:
        return (time() if now is None else now) - float(ban["start_time"]) >= float(ban["duration"])
    except (KeyError, TypeError, ValueError):
        return False
