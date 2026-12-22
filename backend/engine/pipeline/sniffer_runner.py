"""Decoupled Scapy capture runner feeding the bounded PacketQueue."""

from __future__ import annotations

import logging
import os
import threading

from engine.pipeline.event_sink import global_event_sink
from engine.pipeline.housekeeping import HousekeepingScheduler
from engine.pipeline.packet_queue import PacketQueue
from engine.pipeline.processor import PacketProcessor
from ops import metrics as ops_metrics

logger = logging.getLogger(__name__)


def run_capture_loop(stop_event: threading.Event | None = None) -> None:
    """Capture packets on a producer thread and process them on a worker thread."""
    from scapy.all import sniff

    packet_queue = PacketQueue()
    processor = PacketProcessor(event_sink=global_event_sink)
    housekeeping = HousekeepingScheduler(event_sink=global_event_sink)
    stop = stop_event or threading.Event()

    def _consumer():
        while not stop.is_set() or packet_queue.size() > 0:
            pkt = packet_queue.dequeue(timeout=0.05)
            if pkt is None:
                continue
            try:
                processor.process_scapy_packet(pkt)
            except Exception:
                ops_metrics.increment("sniffer_errors")
                logger.exception("packet processing failed; capture continues")
        global_event_sink.flush()

    worker = threading.Thread(target=_consumer, name="packet-processor", daemon=True)
    worker.start()
    housekeeping.start()
    ops_metrics.set_gauge("sniffer_active", 1)

    kwargs = {"prn": packet_queue.enqueue, "store": False}
    iface = os.getenv("FIREWALL_INTERFACE", "").strip()
    bpf = os.getenv("FIREWALL_BPF_FILTER", "").strip()
    if iface:
        kwargs["iface"] = iface
    if bpf:
        kwargs["filter"] = bpf

    try:
        sniff(**kwargs)
    except Exception:
        ops_metrics.increment("sniffer_errors")
        logger.exception("Packet capture unavailable; live traffic ingestion is disabled")
    finally:
        stop.set()
        worker.join(timeout=3.0)
        housekeeping.stop()
        global_event_sink.flush()
        ops_metrics.set_gauge("sniffer_active", 0)
