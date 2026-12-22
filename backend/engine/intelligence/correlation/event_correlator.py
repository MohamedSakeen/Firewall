"""Event correlator linking alerts into persistent Incident records."""

from __future__ import annotations

import logging
import threading
import time

from engine.intelligence.incidents.incident_engine import Incident

logger = logging.getLogger(__name__)


class EventCorrelator:
    """Correlates security alerts into active Incident objects (300s window)."""

    def __init__(self, time_window=300, max_incidents=2000, persist=True):
        self.time_window = time_window
        self.max_incidents = max_incidents
        self._persist = persist
        self.active_incidents = {}  # attacker_ip -> Incident
        self.incident_counter = 1000
        self._lock = threading.Lock()

    def process_alert(self, alert_dict):
        attacker_ip = alert_dict.get("src_ip", "0.0.0.0")
        now = time.time()

        with self._lock:
            if attacker_ip in self.active_incidents:
                incident = self.active_incidents[attacker_ip]
                if now - incident.updated_at > self.time_window:
                    incident.status = "CLOSED"
                    self.incident_counter += 1
                    incident = Incident(f"INC-{self.incident_counter}", attacker_ip)
                    self.active_incidents[attacker_ip] = incident
            else:
                if len(self.active_incidents) >= self.max_incidents:
                    oldest_ip = min(self.active_incidents, key=lambda k: self.active_incidents[k].updated_at)
                    self.active_incidents.pop(oldest_ip, None)
                self.incident_counter += 1
                incident = Incident(f"INC-{self.incident_counter}", attacker_ip)
                self.active_incidents[attacker_ip] = incident

            incident.add_alert(alert_dict)
            snapshot = incident.to_dict()

        if self._persist:
            try:
                from storage.repositories.state_repo import upsert_incident

                upsert_incident(snapshot)
            except Exception:
                logger.debug("could not persist incident %s", snapshot.get("incident_id"))
        return incident

    def get_all_incidents(self):
        with self._lock:
            return [inc.to_dict() for inc in self.active_incidents.values()]


global_event_correlator = EventCorrelator()
