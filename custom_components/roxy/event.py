"""Ereignis-Entität: wird bei jedem abgeschlossenen Bezug ausgelöst (für Automationen)."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.event import EventEntity, EventEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RoxyConfigEntry
from .const import EVENT_SHOT_FINISHED
from .coordinator import ShotOrder
from .entity import RoxyEntity
from .protocol import ShotResult

SHOT_EVENT = EventEntityDescription(
    key="shot",
    translation_key="shot",
    event_types=[EVENT_SHOT_FINISHED],
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoxyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([RoxyShotEvent(entry.runtime_data, SHOT_EVENT)])


class RoxyShotEvent(RoxyEntity, EventEntity):
    """Bezug beendet: Dauer, Gewicht, Zielgewicht, max. Druck, mittlere Brühtemperatur."""

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_shot_listener(self._on_shot, ShotOrder.EVENT)
        )

    def _handle_update(self) -> None:
        """Nur bei einem neuen Bezug schreiben."""

    @callback
    def _on_shot(self, shot: ShotResult, at: datetime) -> None:
        self._trigger_event(EVENT_SHOT_FINISHED, shot.summary())
        self.async_write_ha_state()
