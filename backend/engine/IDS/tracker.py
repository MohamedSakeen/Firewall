"""Bounded sliding-window observation tracker for IDS detectors."""

from __future__ import annotations

from engine.common.ttl_window import BoundedEventWindow

DEFAULT_MAX_KEYS = 10_000
DEFAULT_MAX_EVENTS_PER_KEY = 2_000

_window = BoundedEventWindow(
    max_keys=DEFAULT_MAX_KEYS,
    max_events_per_key=DEFAULT_MAX_EVENTS_PER_KEY,
)


def add_events(key, metadata, timestamp=None):
    _window.add(key, metadata, timestamp=timestamp)


def get_events(key):
    return _window.get(key)


def get_recent_events(key, window_seconds, now=None):
    return _window.recent(key, window_seconds, now=now)


def evict_stale_events(max_age_seconds=3600, now=None):
    return _window.evict_older_than(max_age_seconds, now=now)


def clear_events(key=None):
    """Forget observations for one key, or for all keys when key is None."""
    _window.clear(key)


def tracker_key_count():
    return _window.key_count()
