"""Raumklima: Temperatur und Luftfeuchte aus Sensoren, die es in Home Assistant schon gibt.

Es gilt, was in den Optionen ausgewählt ist, sonst der Bereich der Maschine: erst die Sensoren, die
in Home Assistant für ihn festgelegt sind, dann das einzige Gerät dort, das beides misst. Ein
Fühler, der nur die Temperatur kennt, zählt nicht: Der steckt vielleicht im Kühlschrank.
"""

from __future__ import annotations

from collections.abc import Callable
from math import isfinite

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT, UnitOfTemperature
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util.unit_conversion import TemperatureConverter

from .advice import Room
from .const import CONF_ROOM_HUMIDITY, CONF_ROOM_TEMP

_KINDS = (SensorDeviceClass.TEMPERATURE, SensorDeviceClass.HUMIDITY)
_REGISTRIES = (
    ar.EVENT_AREA_REGISTRY_UPDATED,
    dr.EVENT_DEVICE_REGISTRY_UPDATED,
    er.EVENT_ENTITY_REGISTRY_UPDATED,
)


class RoomSensors:
    """Temperatur und Luftfeuchte im Raum der Maschine."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self._listeners: list[CALLBACK_TYPE] = []
        self._tracked: list[str] = []
        self._untrack: CALLBACK_TYPE | None = None
        self._last = Room()

    @property
    def now(self) -> Room:
        temp, humidity = self.sources
        return Room(self._temperature(temp), self._humidity(humidity))

    @property
    def sources(self) -> tuple[str | None, str | None]:
        """Entitäten für Temperatur und Luftfeuchte."""
        options = self._entry.options
        temp, humidity = options.get(CONF_ROOM_TEMP), options.get(CONF_ROOM_HUMIDITY)
        if temp and humidity:
            return temp, humidity
        found_temp, found_humidity = self.found
        return temp or found_temp, humidity or found_humidity

    @property
    def found(self) -> tuple[str | None, str | None]:
        """Was der Bereich der Maschine hergibt."""
        devices = dr.async_get(self._hass)
        machines = dr.async_entries_for_config_entry(devices, self._entry.entry_id)
        area_id = next((device.area_id for device in machines if device.area_id), None)
        area = area_id and ar.async_get(self._hass).async_get_area(area_id)
        if not area:
            return None, None
        temp, humidity = area.temperature_entity_id, area.humidity_entity_id
        if temp or humidity:
            return temp, humidity
        rooms = [
            pair
            for device in dr.async_entries_for_area(devices, area_id)
            if (pair := self._measures_both(device.id)) is not None
        ]
        return rooms[0] if len(rooms) == 1 else (None, None)

    def _measures_both(self, device_id: str) -> tuple[str, str] | None:
        sensors = [
            entity
            for entity in er.async_entries_for_device(er.async_get(self._hass), device_id)
            if entity.domain == "sensor" and entity.entity_category is None
        ]
        by_kind = [
            [e.entity_id for e in sensors if (e.device_class or e.original_device_class) == kind]
            for kind in _KINDS
        ]
        if any(len(ids) != 1 for ids in by_kind):
            return None
        return by_kind[0][0], by_kind[1][0]

    def _value(self, entity_id: str | None) -> tuple[float, str | None] | None:
        state = entity_id and self._hass.states.get(entity_id)
        if not state:
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        return (value, state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)) if isfinite(value) else None

    def _temperature(self, entity_id: str | None) -> float | None:
        if (known := self._value(entity_id)) is None:
            return None
        value, unit = known
        if unit in TemperatureConverter.VALID_UNITS:
            value = TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)
        return round(value, 1)

    def _humidity(self, entity_id: str | None) -> float | None:
        known = self._value(entity_id)
        return round(known[0]) if known is not None and 0 <= known[0] <= 100 else None

    # ------------------------------------------------------------------ Änderungen

    @callback
    def async_add_listener(self, update_callback: Callable[[], None]) -> CALLBACK_TYPE:
        """Wird aufgerufen, wenn sich ein Wert ändert."""
        self._listeners.append(update_callback)
        return lambda: self._listeners.remove(update_callback)

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Sensoren beobachten, auch wenn sie sich später ändern."""
        unsubs = [self._hass.bus.async_listen(kind, self._on_registry) for kind in _REGISTRIES]
        self.async_refresh()

        @callback
        def stop() -> None:
            for unsub in unsubs:
                unsub()
            if self._untrack is not None:
                self._untrack()
                self._untrack = None

        return stop

    @callback
    def async_refresh(self) -> None:
        """Nachsehen, welche Sensoren gelten."""
        tracked = [entity_id for entity_id in self.sources if entity_id]
        if tracked != self._tracked:
            if self._untrack is not None:
                self._untrack()
            self._tracked = tracked
            self._untrack = (
                async_track_state_change_event(self._hass, tracked, self._on_state)
                if tracked
                else None
            )
        self._check()

    @callback
    def _on_registry(self, _event: Event) -> None:
        self.async_refresh()

    @callback
    def _on_state(self, _event: Event) -> None:
        self._check()

    def _check(self) -> None:
        if (now := self.now) == self._last:
            return
        self._last = now
        for update_callback in list(self._listeners):
            update_callback()
