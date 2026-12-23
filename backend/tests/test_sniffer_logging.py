"""Verify capture callback never returns bool (which Scapy prints per packet)."""

from engine.pipeline.packet_queue import PacketQueue
from engine.pipeline.sniffer_runner import _capture_callback


def test_capture_callback_returns_none_and_tracks_drops():
    q = PacketQueue(maxsize=1)
    state = {"enqueued": 0, "last_drop_log": 0.0}
    cb = _capture_callback(q, state)

    assert cb(object()) is None
    assert state["enqueued"] == 1
    assert cb(object()) is None
    assert q.dropped == 1
