"""Diagnose: Zustand und Rohnachrichten (hilft, wenn eine Maschinen-Firmware etwas ändert)."""

from __future__ import annotations

import dataclasses
from typing import Any

from homeassistant.core import HomeAssistant

from . import RoxyConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: RoxyConfigEntry
) -> dict[str, Any]:
    c = entry.runtime_data
    state = dataclasses.asdict(c.state)
    state["samples"] = len(state["samples"])
    barista = c.barista.as_dict()
    for shot in barista["shots"]:
        del shot["curve"]  # die letzten Bezüge stehen vollständig in raw_shots
    return {
        "options": dict(entry.options),
        "connected": c.connected,
        "connection": dataclasses.asdict(c.connection),
        "paused_until": c.paused_until.isoformat() if c.paused_until else None,
        "state": state,
        "last_shot": c.last_shot.summary() if c.last_shot else None,
        "barista": barista,
        "raw_messages": list(c.raw_messages),
        "raw_shots": list(c.raw_shots),
    }
