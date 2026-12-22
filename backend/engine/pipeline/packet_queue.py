"""Bounded ingestion queue decoupling Scapy capture from processing."""

from __future__ import annotations

import queue

from ops import metrics as ops_metrics

DEFAULT_QUEUE_SIZE = 10_000


class PacketQueue:
    """Thread-safe bounded packet queue with drop accounting."""

    def __init__(self, maxsize: int = DEFAULT_QUEUE_SIZE):
        self._queue: queue.Queue = queue.Queue(maxsize=max(1, int(maxsize)))
        self.dropped = 0

    def enqueue(self, packet) -> bool:
        try:
            self._queue.put_nowait(packet)
            return True
        except queue.Full:
            self.dropped += 1
            ops_metrics.increment("packets_dropped")
            return False

    def dequeue(self, timeout: float = 0.25):
        try:
            return self._queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def size(self) -> int:
        return self._queue.qsize()
