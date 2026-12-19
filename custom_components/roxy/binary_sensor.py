"""Binärsensoren: verbunden, Bezug läuft, Maschine bereit."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RoxyConfigEntry
from .coordinator import RoxyCoordinator
from .entity import RoxyEntity


@dataclass(frozen=True, kw_only=True)
class RoxyBinaryDescription(BinarySensorEntityDescription):
    is_on_fn: Callable[[RoxyCoordinator], bool | None]
    available_fn: Callable[[RoxyCoordinator], bool] = lambda c: c.connected


def _ready(c: RoxyCoordinator) -> bool | None:
    st = c.state
    if st.temp_heater is None or st.temp_target is None:
        return None
    return st.temp_heater >= st.temp_target - c.ready_delta


BINARY_SENSORS: tuple[RoxyBinaryDescription, ...] = (
    RoxyBinaryDescription(
        key="connected",
        translation_key="connected",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda c: c.connected,
        available_fn=lambda c: True,
    ),
    RoxyBinaryDescription(
        key="brewing",
        translation_key="brewing",
        device_class=BinarySensorDeviceClass.RUNNING,
        is_on_fn=lambda c: c.state.brewing,
    ),
    RoxyBinaryDescription(
        key="ready",
        translation_key="ready",
        is_on_fn=_ready,
        available_fn=lambda c: c.connected and c.state.have_temp,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoxyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(RoxyBinarySensor(coordinator, d) for d in BINARY_SENSORS)


class RoxyBinarySensor(RoxyEntity, BinarySensorEntity):
    entity_description: RoxyBinaryDescription

    @property
    def available(self) -> bool:
        return self.entity_description.available_fn(self.coordinator)

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.is_on_fn(self.coordinator)
