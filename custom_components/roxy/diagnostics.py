"""Diagnose: Zustand und die letzten Rohnachrichten (hilft, wenn eine Maschinen-Firmware etwas ändert)."""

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
    return {
        "options": dict(entry.options),
        "connected": c.connected,
        "paused_until": c.paused_until.isoformat() if c.paused_until else None,
        "state": state,
        "last_shot": c.last_shot.summary() if c.last_shot else None,
        "raw_messages": list(c.raw_messages),
    }
