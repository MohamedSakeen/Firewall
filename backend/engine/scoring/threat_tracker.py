"""Bounded per-source threat event tracker for scoring and correlation."""

from __future__ import annotations

from time import time

from engine.common.ttl_window import BoundedEventWindow

DEFAULT_MAX_SOURCES = 10_000
DEFAULT_MAX_EVENTS_PER_SOURCE = 500

_window = BoundedEventWindow(
    max_keys=DEFAULT_MAX_SOURCES,
    max_events_per_key=DEFAULT_MAX_EVENTS_PER_SOURCE,
)


def add_threat_event(src_ip, attack_type, score, timestamp=None):
    stamp = time() if timestamp is None else float(timestamp)
    _window.add(
        src_ip,
        {"attack": attack_type, "score": score},
        timestamp=stamp,
    )


def get_threat_event(src_ip):
    """Return compatibility list of {timestamp, attack, score} dicts."""
    return [
        {
            "timestamp": entry["timestamp"],
            "attack": entry["data"].get("attack"),
            "score": entry["data"].get("score"),
        }
        for entry in _window.get(src_ip)
    ]


def evict_stale_threats(max_age_seconds=3600, now=None):
    return _window.evict_older_than(max_age_seconds, now=now)


def clear_threat_events(src_ip=None):
    _window.clear(src_ip)
