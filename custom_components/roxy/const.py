"""Konstanten der Roxy-Espresso-Integration."""

from __future__ import annotations

DOMAIN = "roxy"
DEVICE_NAME = "ROXY"

SERVICE_UUID = "3f9a5dd1-37be-4822-a1f0-0f4e5d71176d"
SHOT_UUID = "a85d53b6-73ff-464c-bd19-7e3882fc87bd"  # SHOT: alle ~400 ms während des Bezugs
TEMP_UUID = "e0da30a1-7e0d-4a1e-8a08-cd4bb5dc8d83"  # TEMP: alle 1–2 s

CONF_PAUSE_MINUTES = "pause_minutes"
CONF_MIN_SHOT_SECONDS = "min_shot_seconds"
CONF_READY_DELTA = "ready_delta"
DEFAULT_PAUSE_MINUTES = 5
DEFAULT_MIN_SHOT_SECONDS = 5
DEFAULT_READY_DELTA = 1.5  # °C unter Ziel gilt als "bereit"

# Nach dem Bezugsende kommen noch einige Pakete mit dem Endgewicht.
FINALIZE_DELAY_S = 3.0
RECONNECT_MIN_S = 5.0
RECONNECT_MAX_S = 60.0
WAIT_FOR_ADVERTISEMENT_S = 60.0

EVENT_SHOT_FINISHED = "shot_finished"
