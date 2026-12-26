"""Zahlenfeld: aktuelle Einstellung der Mühle."""

from __future__ import annotations

from homeassistant.components.number import (
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RoxyConfigEntry
from .const import MAX_GRIND
from .entity import RoxyBaristaEntity

GRIND = NumberEntityDescription(
    key="grind",
    translation_key="grind",
    entity_category=EntityCategory.CONFIG,
    mode=NumberMode.BOX,
    native_min_value=0,
    native_max_value=MAX_GRIND,
    native_step=0.01,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoxyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([RoxyGrindNumber(entry.runtime_data, GRIND)])


class RoxyGrindNumber(RoxyBaristaEntity, NumberEntity):
    """Mit dieser Zahl kann der Barista „11 statt 12“ sagen statt nur „eine Stufe feiner“."""

    @property
    def native_value(self) -> float | None:
        return self.coordinator.barista.grind

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.barista.async_set_grind(value)
