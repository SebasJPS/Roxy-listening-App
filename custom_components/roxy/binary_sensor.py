"""Binärsensoren: verbunden, Bezug läuft, Maschine bereit, Waage verbunden, Anzeige für Displays."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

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
from .display import DISPLAY, RoxyDisplay
from .entity import RoxyEntity, RoxyScaleEntity


@dataclass(frozen=True, kw_only=True)
class RoxyBinaryDescription(BinarySensorEntityDescription):
    is_on_fn: Callable[[RoxyCoordinator], bool | None]
    available_fn: Callable[[RoxyCoordinator], bool] = lambda c: c.connected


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
        is_on_fn=lambda c: c.ready,
        available_fn=lambda c: c.connected and c.state.have_temp,
    ),
)

SCALE_CONNECTED = BinarySensorEntityDescription(
    key="scale_connected",
    translation_key="scale_connected",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoxyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(RoxyBinarySensor(coordinator, d) for d in BINARY_SENSORS)
    async_add_entities([RoxyDisplay(coordinator, DISPLAY)])
    if (scale := coordinator.scale) is not None:
        async_add_entities([RoxyScaleConnected(coordinator, scale, SCALE_CONNECTED)])


class RoxyBinarySensor(RoxyEntity, BinarySensorEntity):
    entity_description: RoxyBinaryDescription

    @property
    def available(self) -> bool:
        return self.entity_description.available_fn(self.coordinator)

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.is_on_fn(self.coordinator)


class RoxyScaleConnected(RoxyScaleEntity, BinarySensorEntity):
    """Aus heißt meist: Die Waage ist aus. Sonst steht im Attribut, woran es scheitert."""

    _unrecorded_attributes = frozenset({"error"})

    @property
    def is_on(self) -> bool:
        return self.scale.connected

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"error": self.scale.error}
