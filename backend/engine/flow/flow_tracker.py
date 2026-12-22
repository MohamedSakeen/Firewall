"""Thread-safe, memory-bounded flow tracker with idle timeout cleanup."""

from __future__ import annotations

import threading
import time
from collections import OrderedDict, deque

from engine.flow.flow_model import Flow

DEFAULT_MAX_ACTIVE_FLOWS = 20_000
DEFAULT_MAX_CLOSED_FLOWS = 5_000


class FlowTracker:
    """Manages active and historic network flows with bounded memory."""

    def __init__(
        self,
        idle_timeout=30.0,
        max_active_flows=DEFAULT_MAX_ACTIVE_FLOWS,
        max_closed_flows=DEFAULT_MAX_CLOSED_FLOWS,
    ):
        self.active_flows: OrderedDict[str, Flow] = OrderedDict()
        self.closed_flows: deque[Flow] = deque(maxlen=max(1, int(max_closed_flows)))
        self.idle_timeout = idle_timeout
        self.max_active_flows = max(1, int(max_active_flows))
        self._lock = threading.Lock()

    def process_packet(self, normalized_packet):
        src_ip = normalized_packet.get("src_ip")
        dst_ip = normalized_packet.get("dst_ip")
        src_port = normalized_packet.get("src_port")
        dst_port = normalized_packet.get("dst_port")
        protocol = normalized_packet.get("protocol", "IP")

        if not src_ip or not dst_ip:
            return None

        flow_id = Flow.generate_flow_id(src_ip, dst_ip, src_port, dst_port, protocol)

        with self._lock:
            flow = self.active_flows.get(flow_id)
            if flow is None:
                while len(self.active_flows) >= self.max_active_flows:
                    _, evicted = self.active_flows.popitem(last=False)
                    evicted.state = "EVICTED"
                    self.closed_flows.append(evicted)
                flow = Flow(src_ip, dst_ip, src_port, dst_port, protocol)
                self.active_flows[flow_id] = flow
            else:
                self.active_flows.move_to_end(flow_id)

            flow.update_with_packet(normalized_packet)

            if flow.state == "CLOSED":
                self.closed_flows.append(flow)
                self.active_flows.pop(flow_id, None)

            return flow

    def cleanup_idle_flows(self, now=None):
        """Move idle flows to closed_flows and return the expired list."""
        current = time.time() if now is None else now
        expired = []
        with self._lock:
            expired_ids = [
                flow_id
                for flow_id, flow in self.active_flows.items()
                if current - flow.last_packet_time > self.idle_timeout
            ]
            for fid in expired_ids:
                flow = self.active_flows.pop(fid)
                flow.state = "IDLE"
                self.closed_flows.append(flow)
                expired.append(flow)
        return expired

    def get_all_active_flows(self):
        with self._lock:
            return [flow.to_dict() for flow in self.active_flows.values()]

    def get_all_flows(self):
        with self._lock:
            return [
                flow.to_dict()
                for flow in list(self.active_flows.values()) + list(self.closed_flows)
            ]

    def get_flow_count(self):
        with self._lock:
            return len(self.active_flows)


# Global singleton flow tracker instance
global_flow_tracker = FlowTracker()
