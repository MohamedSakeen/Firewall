"""Verify bounded memory behavior across sliding windows, dedupe, and flow tracking."""

from engine.common.ttl_window import BoundedEventWindow
from engine.flow.flow_tracker import FlowTracker
from engine.flow.window_aggregator import WindowAggregator
from engine.IDS.dedupe import AlertDeduplicator


def test_bounded_event_window_caps_keys_and_events():
    win = BoundedEventWindow(max_keys=3, max_events_per_key=2)
    for i in range(5):
        win.add(f"ip-{i}", {"n": i}, timestamp=100 + i)
    assert win.key_count() == 3
    assert win.get("ip-0") == []

    for j in range(5):
        win.add("ip-4", {"j": j}, timestamp=200 + j)
    assert len(win.get("ip-4")) == 2
    assert win.evict_older_than(10, now=500) > 0
    assert win.key_count() == 0


def test_deduplicator_evicts_and_caps():
    d = AlertDeduplicator(max_entries=2)
    assert d.should_emit(("a", "R1"), 10, now=1) is True
    assert d.should_emit(("b", "R1"), 10, now=2) is True
    assert d.should_emit(("c", "R1"), 10, now=3) is True
    assert d.size() == 2
    assert d.evict_older_than(5, now=100) == 2
    assert d.size() == 0


def test_flow_tracker_caps_active_and_closed_flows():
    tracker = FlowTracker(idle_timeout=1.0, max_active_flows=2, max_closed_flows=2)
    for port in (1000, 1001, 1002, 1003):
        tracker.process_packet({
            "src_ip": "10.0.0.1", "dst_ip": "10.0.0.2",
            "src_port": port, "dst_port": 80, "protocol": "TCP", "size": 60,
        })
    assert tracker.get_flow_count() == 2
    assert len(tracker.closed_flows) == 2


def test_window_aggregator_is_bounded():
    agg = WindowAggregator(max_samples=3)
    for i in range(5):
        agg.add_flow_sample({"src_ip": "10.0.0.1", "dst_ip": "10.0.0.2", "packet_count": 1, "bytes_sent": 40, "bytes_received": 0, "syn_count": 0, "rst_count": 0, "duration": 0.1}, timestamp=1000 + i)
    assert len(agg.flow_samples) == 3
