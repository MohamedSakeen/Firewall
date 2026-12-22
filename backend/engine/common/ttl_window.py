"""Thread-safe bounded sliding-window event storage with TTL eviction."""

from __future__ import annotations

import threading
from collections import OrderedDict, deque
from time import time

DEFAULT_MAX_KEYS = 10_000
DEFAULT_MAX_EVENTS_PER_KEY = 2_000


class BoundedEventWindow:
    """Store timestamped metadata per key without unbounded memory growth.

    Keys are tracked in LRU order so high-cardinality floods cannot exhaust
    memory. Per-key event histories use fixed-size deques.
    """

    def __init__(
        self,
        max_keys: int = DEFAULT_MAX_KEYS,
        max_events_per_key: int = DEFAULT_MAX_EVENTS_PER_KEY,
    ):
        self.max_keys = max(1, int(max_keys))
        self.max_events_per_key = max(1, int(max_events_per_key))
        self._buckets: OrderedDict[str, deque] = OrderedDict()
        self._lock = threading.RLock()

    def add(self, key: str, metadata: dict, timestamp: float | None = None) -> None:
        stamp = time() if timestamp is None else float(timestamp)
        entry = {"timestamp": stamp, "data": metadata}
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                while len(self._buckets) >= self.max_keys:
                    self._buckets.popitem(last=False)
                bucket = deque(maxlen=self.max_events_per_key)
                self._buckets[key] = bucket
            else:
                self._buckets.move_to_end(key)
            bucket.append(entry)

    def get(self, key: str) -> list[dict]:
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                return []
            self._buckets.move_to_end(key)
            return list(bucket)

    def recent(self, key: str, window_seconds: float, now: float | None = None) -> list[dict]:
        curr = time() if now is None else float(now)
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                return []
            self._buckets.move_to_end(key)
            return [
                event
                for event in bucket
                if 0 <= (curr - event["timestamp"]) <= window_seconds
            ]

    def evict_older_than(self, max_age_seconds: float, now: float | None = None) -> int:
        curr = time() if now is None else float(now)
        cutoff = curr - max_age_seconds
        removed = 0
        with self._lock:
            empty_keys = []
            for key, bucket in self._buckets.items():
                while bucket and bucket[0]["timestamp"] < cutoff:
                    bucket.popleft()
                    removed += 1
                if not bucket:
                    empty_keys.append(key)
            for key in empty_keys:
                self._buckets.pop(key, None)
        return removed

    def clear(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._buckets.clear()
            else:
                self._buckets.pop(key, None)

    def key_count(self) -> int:
        with self._lock:
            return len(self._buckets)
