"""Decoupled Scapy capture runner feeding the bounded PacketQueue."""

from __future__ import annotations

import logging
import os
import threading
import time

from engine.pipeline.event_sink import global_event_sink
from engine.pipeline.housekeeping import HousekeepingScheduler
from engine.pipeline.packet_queue import PacketQueue
from engine.pipeline.processor import PacketProcessor
from ops import metrics as ops_metrics

logger = logging.getLogger(__name__)
DEFAULT_STATS_INTERVAL_SECONDS = 10.0


def _capture_callback(packet_queue: PacketQueue, state: dict):
    """Wrap enqueue so Scapy always receives None (prevents printing 'True'/'False')."""

    def _on_packet(packet):
        accepted = packet_queue.enqueue(packet)
        if accepted:
            state["enqueued"] += 1
        else:
            now = time.monotonic()
            if now - state["last_drop_log"] >= 5.0:
                state["last_drop_log"] = now
                logger.warning(
                    "Capture queue full; dropped %d packet(s) so far",
                    packet_queue.dropped,
                )
        return None

    return _on_packet


def _log_packet_outcome(result: dict, state: dict) -> None:
    if not isinstance(result, dict):
        return
    entry = result.get("entry") or {}
    decision = result.get("decision") or "ALLOWED"
    alerts = result.get("alerts") or []

    if decision != "ALLOWED":
        state["blocked"] += 1
        logger.warning(
            "POLICY %s | %s:%s -> %s:%s (%s)",
            decision,
            entry.get("src_ip"),
            entry.get("src_port") or "-",
            entry.get("dst_ip"),
            entry.get("dst_port") or "-",
            entry.get("protocol") or "IP",
        )

    for alert in alerts:
        state["alerts"] += 1
        logger.warning(
            "ALERT [%s] %s (%s) | src=%s -> dst=%s:%s | score=%s",
            str(alert.get("severity") or "UNKNOWN").upper(),
            alert.get("attack") or "IDS Alert",
            alert.get("rule_id") or "-",
            alert.get("src_ip") or "-",
            entry.get("dst_ip") or "-",
            entry.get("dst_port") or "-",
            alert.get("score") if alert.get("score") is not None else "-",
        )


def run_capture_loop(
    stop_event: threading.Event | None = None,
    *,
    stats_interval: float = DEFAULT_STATS_INTERVAL_SECONDS,
) -> None:
    """Capture packets on a producer thread and process them on a worker thread."""
    from scapy.all import sniff

    packet_queue = PacketQueue()
    processor = PacketProcessor(event_sink=global_event_sink)
    housekeeping = HousekeepingScheduler(event_sink=global_event_sink)
    stop = stop_event or threading.Event()
    state = {
        "enqueued": 0,
        "processed": 0,
        "blocked": 0,
        "alerts": 0,
        "errors": 0,
        "last_drop_log": 0.0,
    }

    def _consumer():
        last_stats = time.monotonic()
        while not stop.is_set() or packet_queue.size() > 0:
            pkt = packet_queue.dequeue(timeout=0.05)
            if pkt is not None:
                try:
                    result = processor.process_scapy_packet(pkt)
                    state["processed"] += 1
                    _log_packet_outcome(result, state)
                except Exception:
                    state["errors"] += 1
                    ops_metrics.increment("sniffer_errors")
                    logger.exception("packet processing failed; capture continues")

            if stats_interval > 0 and time.monotonic() - last_stats >= stats_interval:
                last_stats = time.monotonic()
                logger.info(
                    "STATS | captured=%d processed=%d queued=%d alerts=%d policy_blocks=%d dropped=%d errors=%d",
                    state["enqueued"],
                    state["processed"],
                    packet_queue.size(),
                    state["alerts"],
                    state["blocked"],
                    packet_queue.dropped,
                    state["errors"],
                )
        global_event_sink.flush()

    worker = threading.Thread(target=_consumer, name="packet-processor", daemon=True)
    worker.start()
    housekeeping.start()
    ops_metrics.set_gauge("sniffer_active", 1)

    kwargs = {"prn": _capture_callback(packet_queue, state), "store": False}
    iface = os.getenv("FIREWALL_INTERFACE", "").strip()
    bpf = os.getenv("FIREWALL_BPF_FILTER", "").strip()
    if iface:
        kwargs["iface"] = iface
    if bpf:
        kwargs["filter"] = bpf

    logger.info(
        "Capture started | iface=%s bpf=%s (press Ctrl+C to stop)",
        iface or "default",
        bpf or "none",
    )
    try:
        sniff(**kwargs)
    except KeyboardInterrupt:
        logger.info("Capture interrupted by user; shutting down...")
    except Exception:
        ops_metrics.increment("sniffer_errors")
        logger.exception("Packet capture unavailable; live traffic ingestion is disabled")
    finally:
        stop.set()
        worker.join(timeout=3.0)
        housekeeping.stop()
        global_event_sink.flush()
        ops_metrics.set_gauge("sniffer_active", 0)
        logger.info(
            "Capture stopped | captured=%d processed=%d alerts=%d policy_blocks=%d dropped=%d errors=%d",
            state["enqueued"],
            state["processed"],
            state["alerts"],
            state["blocked"],
            packet_queue.dropped,
            state["errors"],
        )
