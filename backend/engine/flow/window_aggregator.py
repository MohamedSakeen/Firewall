"""Sliding time-window flow metrics aggregator with bounded deque storage."""

from __future__ import annotations

import threading
import time
from collections import deque

DEFAULT_MAX_SAMPLES = 20_000


class WindowAggregator:
    """Aggregates flow metrics over sliding time windows (1s, 10s, 1m, 5m, 1h)."""

    WINDOWS = {
        "1s": 1,
        "10s": 10,
        "1m": 60,
        "5m": 300,
        "1h": 3600,
    }

    def __init__(self, max_samples: int = DEFAULT_MAX_SAMPLES):
        self.flow_samples: deque[tuple[float, dict]] = deque(maxlen=max(1, int(max_samples)))
        self._lock = threading.Lock()

    def add_flow_sample(self, flow_dict, timestamp=None):
        now = time.time() if timestamp is None else float(timestamp)
        cutoff = now - 3600
        with self._lock:
            self.flow_samples.append((now, flow_dict))
            while self.flow_samples and self.flow_samples[0][0] < cutoff:
                self.flow_samples.popleft()

    def prune(self, now=None):
        current = time.time() if now is None else float(now)
        cutoff = current - 3600
        removed = 0
        with self._lock:
            while self.flow_samples and self.flow_samples[0][0] < cutoff:
                self.flow_samples.popleft()
                removed += 1
        return removed

    def get_window_metrics(self, window_key="1m", asset_ip=None):
        window_seconds = self.WINDOWS.get(window_key, 60)
        now = time.time()
        cutoff = now - window_seconds

        with self._lock:
            relevant = [sample for stamp, sample in self.flow_samples if stamp >= cutoff]

        if asset_ip:
            relevant = [
                f for f in relevant
                if f.get("src_ip") == asset_ip or f.get("dst_ip") == asset_ip
            ]

        if not relevant:
            return {
                "window": window_key,
                "asset_ip": asset_ip,
                "flow_count": 0,
                "total_packets": 0,
                "total_bytes": 0,
                "avg_duration": 0.0,
                "syn_ratio": 0.0,
                "rst_ratio": 0.0,
            }

        total_pkts = sum(f.get("packet_count", 0) for f in relevant)
        total_bytes = sum(f.get("bytes_sent", 0) + f.get("bytes_received", 0) for f in relevant)
        total_syn = sum(f.get("syn_count", 0) for f in relevant)
        total_rst = sum(f.get("rst_count", 0) for f in relevant)

        return {
            "window": window_key,
            "asset_ip": asset_ip,
            "flow_count": len(relevant),
            "total_packets": total_pkts,
            "total_bytes": total_bytes,
            "avg_duration": round(sum(f.get("duration", 0.0) for f in relevant) / len(relevant), 4),
            "syn_ratio": round(total_syn / max(1, total_pkts), 4),
            "rst_ratio": round(total_rst / max(1, total_pkts), 4),
        }


global_window_aggregator = WindowAggregator()
