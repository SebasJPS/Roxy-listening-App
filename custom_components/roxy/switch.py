"""Schalter: Bluetooth-Verbindung für die offizielle Roxy-App freigeben."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RoxyConfigEntry
from .entity import RoxyEntity

APP_PAUSE = SwitchEntityDescription(key="app_pause", translation_key="app_pause")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoxyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([RoxyAppPauseSwitch(entry.runtime_data, APP_PAUSE)])


class RoxyAppPauseSwitch(RoxyEntity, SwitchEntity):
    """An = Home Assistant trennt sich, die App kann sich verbinden. Mit Frist geht es selbst aus."""

    @property
    def is_on(self) -> bool:
        return self.coordinator.paused

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        until = self.coordinator.paused_until
        return {"resume_at": until.isoformat() if until else None}

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.coordinator.async_pause()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.async_resume()
