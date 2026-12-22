"""Limit repeated alerts for the same source and rule within one window."""

from __future__ import annotations

import threading
from collections import OrderedDict
from time import time

DEFAULT_MAX_ENTRIES = 10_000


class AlertDeduplicator:
    """Emit at most one alert per key in a trailing window with bounded state."""

    def __init__(self, max_entries: int = DEFAULT_MAX_ENTRIES):
        self.max_entries = max(1, int(max_entries))
        self._last_seen: OrderedDict = OrderedDict()
        self._lock = threading.RLock()

    def should_emit(self, key, window_seconds, now=None):
        current = time() if now is None else now
        with self._lock:
            previous = self._last_seen.get(key)
            if previous is not None and 0 <= current - previous < window_seconds:
                self._last_seen.move_to_end(key)
                return False
            while len(self._last_seen) >= self.max_entries:
                self._last_seen.popitem(last=False)
            self._last_seen[key] = current
            self._last_seen.move_to_end(key)
            return True

    def evict_older_than(self, max_age_seconds, now=None):
        current = time() if now is None else now
        cutoff = current - max_age_seconds
        removed = 0
        with self._lock:
            expired = [key for key, stamp in self._last_seen.items() if stamp < cutoff]
            for key in expired:
                self._last_seen.pop(key, None)
                removed += 1
        return removed

    def clear(self):
        with self._lock:
            self._last_seen.clear()

    def size(self):
        with self._lock:
            return len(self._last_seen)


default_deduplicator = AlertDeduplicator()
