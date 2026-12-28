"""Diagnose: Zustand und Rohnachrichten (hilft, wenn eine Maschinen-Firmware etwas ändert)."""

from __future__ import annotations

import dataclasses
from typing import Any

from homeassistant.core import HomeAssistant

from . import RoxyConfigEntry
from .const import CONF_SCALE


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: RoxyConfigEntry
) -> dict[str, Any]:
    c = entry.runtime_data
    state = dataclasses.asdict(c.state)
    state["samples"] = len(state["samples"])
    barista = c.barista.as_dict()
    for shot in barista["shots"]:
        del shot["curve"]  # die letzten Bezüge stehen vollständig in raw_shots
        del shot["note"]  # persönlich
    return {
        "options": {k: v for k, v in entry.options.items() if k != CONF_SCALE},
        "connected": c.connected,
        "connection": dataclasses.asdict(c.connection),
        "interruptions": [
            {**dataclasses.asdict(item), "at": item.at.isoformat()} for item in c.interruptions
        ],
        "paused_until": c.paused_until.isoformat() if c.paused_until else None,
        "state": state,
        "last_shot": c.last_shot.summary() if c.last_shot else None,
        "barista": barista,
        "scale": c.scale.as_dict() if c.scale else None,
        "raw_messages": list(c.raw_messages),
        "raw_shots": list(c.raw_shots),
    }
