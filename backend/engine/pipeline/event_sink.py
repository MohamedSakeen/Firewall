"""Batched SQLite event writer and throttled Socket.IO publisher."""

from __future__ import annotations

import logging
import threading
import time
from collections import deque

from ops import metrics as ops_metrics
from storage.events import record_events_batch

logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 50
DEFAULT_PACKET_BROADCAST_HZ = 20.0


class EventSink:
    """Buffers durable events for batched SQLite inserts and throttles packet WS frames."""

    def __init__(
        self,
        *,
        batch_size: int = DEFAULT_BATCH_SIZE,
        max_buffer: int = 5_000,
        packet_broadcast_hz: float = DEFAULT_PACKET_BROADCAST_HZ,
        persist: bool = True,
    ):
        self.batch_size = max(1, int(batch_size))
        self.min_packet_interval = 1.0 / max(1.0, float(packet_broadcast_hz))
        self.persist = persist
        self._buffer: deque[tuple[str, dict]] = deque(maxlen=max(self.batch_size, int(max_buffer)))
        self._lock = threading.Lock()
        self._last_packet_emit = 0.0

    def enqueue_event(self, event_type: str, payload: dict) -> None:
        flush_now = False
        with self._lock:
            self._buffer.append((event_type, payload))
            if len(self._buffer) >= self.batch_size:
                flush_now = True
        if flush_now:
            self.flush()

    def flush(self) -> int:
        if not self.persist:
            with self._lock:
                count = len(self._buffer)
                self._buffer.clear()
                return count
        with self._lock:
            if not self._buffer:
                return 0
            batch = list(self._buffer)
            self._buffer.clear()
        try:
            written = record_events_batch(batch)
            ops_metrics.increment("event_writes", written)
            return written
        except Exception:
            ops_metrics.increment("event_write_failures")
            logger.exception("batched event persistence failed (%d events dropped)", len(batch))
            return 0

    def maybe_broadcast_packet(self, entry: dict) -> bool:
        now = time.monotonic()
        if now - self._last_packet_emit < self.min_packet_interval:
            return False
        self._last_packet_emit = now
        try:
            from api.services.websocket_service import broadcast_packet

            broadcast_packet(entry)
            return True
        except Exception:
            return False

    def broadcast(self, topic: str, payload: dict) -> None:
        try:
            from api.services import websocket_service as ws

            handlers = {
                "alert": ws.broadcast_alert,
                "security_event": ws.broadcast_security_event,
                "incident": ws.broadcast_incident_updated,
                "anomaly.detected": ws.broadcast_anomaly_detected,
                "baseline.updated": ws.broadcast_baseline_updated,
                "drift.detected": ws.broadcast_drift_detected,
                "learning.observation": ws.broadcast_learning_observation,
                "learning.rejected": ws.broadcast_learning_rejected,
                "response.recommended": ws.broadcast_response_recommended,
                "response.verified": ws.broadcast_response_verified,
            }
            handler = handlers.get(topic)
            if handler is not None:
                handler(payload)
        except Exception:
            logger.debug("websocket broadcast failed for %s", topic)


global_event_sink = EventSink()
