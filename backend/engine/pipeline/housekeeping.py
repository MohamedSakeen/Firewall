"""Background housekeeping thread: expiry, eviction, and batch flushing."""

from __future__ import annotations

import logging
import threading

from engine.flow.flow_tracker import global_flow_tracker
from engine.flow.window_aggregator import global_window_aggregator
from engine.IDS.dedupe import default_deduplicator
from engine.IDS.tracker import evict_stale_events
from engine.IPS.unblock_manager import cleanup_expired_bans
from engine.response.rollback_manager import global_rollback_manager
from engine.scoring.threat_tracker import evict_stale_threats

logger = logging.getLogger(__name__)


class HousekeepingScheduler:
    """Runs periodic cleanup so memory stays bounded and bans auto-expire."""

    def __init__(self, event_sink, interval_seconds: float = 15.0):
        self.event_sink = event_sink
        self.interval_seconds = max(1.0, float(interval_seconds))
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def run_once(self) -> dict:
        flushed = self.event_sink.flush()
        expired_flows = global_flow_tracker.cleanup_idle_flows()
        global_window_aggregator.prune()
        evicted_ids = evict_stale_events(max_age_seconds=3600)
        evicted_threats = evict_stale_threats(max_age_seconds=3600)
        evicted_dedupe = default_deduplicator.evict_older_than(max_age_seconds=3600)
        expired_bans = cleanup_expired_bans()
        expired_rollbacks = global_rollback_manager.check_expirations()

        if expired_bans:
            try:
                from api.services.live_store import global_live_store

                for ip in expired_bans:
                    global_live_store.record_unblock(ip)
            except Exception:
                pass

        return {
            "flushed_events": flushed,
            "expired_flows": len(expired_flows),
            "evicted_ids": evicted_ids,
            "evicted_threats": evicted_threats,
            "evicted_dedupe": evicted_dedupe,
            "expired_bans": len(expired_bans),
            "expired_rollbacks": len(expired_rollbacks),
        }

    def _loop(self):
        while not self._stop_event.wait(self.interval_seconds):
            try:
                self.run_once()
            except Exception:
                logger.exception("housekeeping tick failed")

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return self._thread
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, name="pipeline-housekeeping", daemon=True)
        self._thread.start()
        return self._thread

    def stop(self):
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
