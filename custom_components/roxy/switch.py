"""Schalter: Bluetooth-Verbindung für die offizielle Roxy-App freigeben."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from . import RoxyConfigEntry
from .entity import RoxyEntity

APP_PAUSE = SwitchEntityDescription(key="app_pause", translation_key="app_pause")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoxyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([RoxyAppPauseSwitch(entry.runtime_data, APP_PAUSE)])


class RoxyAppPauseSwitch(RoxyEntity, SwitchEntity, RestoreEntity):
    """An = Home Assistant trennt sich, die App kann sich verbinden. Mit Frist geht es selbst aus."""

    async def async_added_to_hass(self) -> None:
        """Freigabe über einen Neustart behalten, bevor sich die Integration verbindet."""
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is None or last.state != STATE_ON:
            return
        resume_at = last.attributes.get("resume_at")
        until = dt_util.parse_datetime(resume_at) if resume_at else None
        if until is None or until > dt_util.utcnow():
            self.coordinator.async_pause_until(until)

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
