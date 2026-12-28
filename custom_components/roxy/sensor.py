"""Sensoren: Live-Werte von Maschine und Waage, Temperaturen, Ergebnis des letzten Bezugs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfMass,
    UnitOfPressure,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfVolumeFlowRate,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RoxyConfigEntry
from .bookoo import Reading, shown
from .connection import Status
from .coordinator import ShotOrder
from .entity import RoxyBaristaEntity, RoxyEntity, RoxyScaleEntity
from .protocol import RoxyState, ShotResult


@dataclass(frozen=True, kw_only=True)
class RoxyLiveDescription(SensorEntityDescription):
    """Live-Wert aus dem aktuellen Zustand."""

    value_fn: Callable[[RoxyState], float | None]
    needs_temp: bool = False


@dataclass(frozen=True, kw_only=True)
class RoxyShotDescription(SensorEntityDescription):
    """Wert des zuletzt abgeschlossenen Bezugs."""

    value_fn: Callable[[ShotResult, datetime], Any]


@dataclass(frozen=True, kw_only=True)
class RoxyScaleDescription(SensorEntityDescription):
    """Wert der Waage."""

    value_fn: Callable[[Reading], float | None]


_TEMP = {
    "device_class": SensorDeviceClass.TEMPERATURE,
    "native_unit_of_measurement": UnitOfTemperature.CELSIUS,
    "state_class": SensorStateClass.MEASUREMENT,
    "suggested_display_precision": 1,
}

LIVE_SENSORS: tuple[RoxyLiveDescription, ...] = (
    RoxyLiveDescription(
        key="pressure",
        translation_key="pressure",
        device_class=SensorDeviceClass.PRESSURE,
        native_unit_of_measurement=UnitOfPressure.BAR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda s: s.pressure,
    ),
    RoxyLiveDescription(
        key="flow",
        translation_key="flow",
        device_class=SensorDeviceClass.VOLUME_FLOW_RATE,
        native_unit_of_measurement=UnitOfVolumeFlowRate.MILLILITERS_PER_SECOND,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda s: s.flow,
    ),
    RoxyLiveDescription(
        key="weight",
        translation_key="weight",
        device_class=SensorDeviceClass.WEIGHT,
        native_unit_of_measurement=UnitOfMass.GRAMS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda s: s.weight,
    ),
    RoxyLiveDescription(
        key="target_weight",
        translation_key="target_weight",
        device_class=SensorDeviceClass.WEIGHT,
        native_unit_of_measurement=UnitOfMass.GRAMS,
        suggested_display_precision=1,
        value_fn=lambda s: s.weight_target,
    ),
    RoxyLiveDescription(
        key="shot_time",
        translation_key="shot_time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_display_precision=1,
        value_fn=lambda s: s.shot_time_s,
    ),
    RoxyLiveDescription(
        key="brew_temperature",
        translation_key="brew_temperature",
        value_fn=lambda s: s.temp_brew,
        needs_temp=True,
        **_TEMP,
    ),
    RoxyLiveDescription(
        key="heater_temperature",
        translation_key="heater_temperature",
        value_fn=lambda s: s.temp_heater,
        needs_temp=True,
        **_TEMP,
    ),
    RoxyLiveDescription(
        key="target_temperature",
        translation_key="target_temperature",
        value_fn=lambda s: s.temp_target,
        needs_temp=True,
        **{**_TEMP, "state_class": None},
    ),
)

SHOT_SENSORS: tuple[RoxyShotDescription, ...] = (
    RoxyShotDescription(
        key="last_shot",
        translation_key="last_shot",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda shot, at: at,
    ),
    RoxyShotDescription(
        key="last_shot_duration",
        translation_key="last_shot_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda shot, at: round(shot.duration_s, 1),
    ),
    RoxyShotDescription(
        key="last_shot_weight",
        translation_key="last_shot_weight",
        device_class=SensorDeviceClass.WEIGHT,
        native_unit_of_measurement=UnitOfMass.GRAMS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda shot, at: round(shot.weight_g, 1),
    ),
    RoxyShotDescription(
        key="last_shot_max_pressure",
        translation_key="last_shot_max_pressure",
        device_class=SensorDeviceClass.PRESSURE,
        native_unit_of_measurement=UnitOfPressure.BAR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda shot, at: round(shot.max_pressure_bar, 1),
    ),
    RoxyShotDescription(
        key="last_shot_brew_temperature",
        translation_key="last_shot_brew_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda shot, at: (
            None if shot.avg_brew_temp_c is None else round(shot.avg_brew_temp_c, 1)
        ),
    ),
)

# Attribute von "Letzter Bezug", die einen Neustart überstehen
LAST_SHOT_ATTRIBUTES = (
    "duration_s",
    "weight_g",
    "target_weight_g",
    "max_pressure_bar",
    "avg_brew_temp_c",
    "complete",
    "curve",
)

SCALE_SENSORS: tuple[RoxyScaleDescription, ...] = (
    RoxyScaleDescription(
        key="scale_weight",
        translation_key="scale_weight",
        device_class=SensorDeviceClass.WEIGHT,
        native_unit_of_measurement=UnitOfMass.GRAMS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda r: shown(r.weight),
    ),
    RoxyScaleDescription(
        key="scale_flow",
        translation_key="scale_flow",
        native_unit_of_measurement="g/s",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda r: shown(r.flow),
    ),
    RoxyScaleDescription(
        key="scale_timer",
        translation_key="scale_timer",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_display_precision=0,
        value_fn=lambda r: shown(r.timer),
    ),
    RoxyScaleDescription(
        key="scale_battery",
        translation_key="scale_battery",
        device_class=SensorDeviceClass.BATTERY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda r: r.battery,
    ),
)

CONNECTION = SensorEntityDescription(
    key="connection",
    translation_key="connection",
    device_class=SensorDeviceClass.ENUM,
    entity_category=EntityCategory.DIAGNOSTIC,
    options=[status.value for status in Status],
)

ADVICE = SensorEntityDescription(key="advice", translation_key="advice")

SHOT_COUNT = SensorEntityDescription(
    key="shot_count",
    translation_key="shot_count",
    state_class=SensorStateClass.TOTAL_INCREASING,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoxyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [RoxyLiveSensor(coordinator, d) for d in LIVE_SENSORS]
    entities += [RoxyShotSensor(coordinator, d) for d in SHOT_SENSORS]
    entities.append(RoxyShotCountSensor(coordinator, SHOT_COUNT))
    entities.append(RoxyAdviceSensor(coordinator, ADVICE))
    entities.append(RoxyConnectionSensor(coordinator, CONNECTION))
    if (scale := coordinator.scale) is not None:
        entities += [RoxyScaleSensor(coordinator, scale, d) for d in SCALE_SENSORS]
    async_add_entities(entities)


class RoxyLiveSensor(RoxyEntity, SensorEntity):
    """Wert, der nur bei bestehender Verbindung gilt."""

    entity_description: RoxyLiveDescription

    @property
    def available(self) -> bool:
        st = self.coordinator.state
        if not self.coordinator.connected:
            return False
        return st.have_temp or not self.entity_description.needs_temp

    @property
    def native_value(self) -> float | None:
        return self.entity_description.value_fn(self.coordinator.state)


class RoxyShotSensor(RoxyEntity, RestoreSensor):
    """Ergebnis des letzten Bezugs; bleibt über Neustarts erhalten."""

    entity_description: RoxyShotDescription
    _unrecorded_attributes = frozenset({"curve"})

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_sensor_data()) is not None:
            self._attr_native_value = last.native_value
        if (
            self.entity_description.key == "last_shot"
            and (state := await self.async_get_last_state()) is not None
        ):
            self._attr_extra_state_attributes = {
                key: state.attributes[key]
                for key in LAST_SHOT_ATTRIBUTES
                if key in state.attributes
            }
        order = (
            ShotOrder.LAST_SHOT
            if self.entity_description.key == "last_shot"
            else ShotOrder.RESULT
        )
        self.async_on_remove(self.coordinator.async_add_shot_listener(self._on_shot, order))

    def _handle_update(self) -> None:
        """Nur bei einem neuen Bezug schreiben, nicht bei jedem Datenpaket."""

    @callback
    def _on_shot(self, shot: ShotResult, at: datetime) -> None:
        self._attr_native_value = self.entity_description.value_fn(shot, at)
        if self.entity_description.key == "last_shot":
            self._attr_extra_state_attributes = {
                **shot.summary(),
                "curve": shot.curve(),
            }
        self.async_write_ha_state()


class RoxyShotCountSensor(RoxyEntity, RestoreSensor):
    """Zählt die Bezüge, die Home Assistant mitbekommen hat."""

    _attr_native_value: int = 0

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_sensor_data()) is not None:
            try:
                self._attr_native_value = int(last.native_value or 0)
            except (TypeError, ValueError):
                self._attr_native_value = 0
        self.async_on_remove(self.coordinator.async_add_shot_listener(self._on_shot))

    def _handle_update(self) -> None:
        """Nur bei einem neuen Bezug schreiben."""

    @callback
    def _on_shot(self, shot: ShotResult, at: datetime) -> None:
        self._attr_native_value += 1
        self.async_write_ha_state()


class RoxyAdviceSensor(RoxyBaristaEntity, SensorEntity):
    """Was der Barista zum letzten Bezug rät: kurz als Zustand, ausführlich im Attribut."""

    @property
    def native_value(self) -> str | None:
        return self.coordinator.barista.headline(self.hass.config.language)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"text": self.coordinator.barista.text(self.hass.config.language)}


class RoxyConnectionSensor(RoxyEntity, SensorEntity):
    """Warum gerade Werte ankommen oder nicht: kurz als Zustand, ausführlich in den Attributen."""

    _unrecorded_attributes = frozenset({"text", "error", "signal", "adapter", "interruptions"})

    @property
    def native_value(self) -> str:
        return self.coordinator.connection.status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        connection = self.coordinator.connection
        return {
            "text": self.coordinator.connection_text(self.hass.config.language),
            "error": connection.error,
            "signal": connection.signal,
            "adapter": connection.adapter,
            "interruptions": self.coordinator.recent_interruptions,
        }


class RoxyScaleSensor(RoxyScaleEntity, SensorEntity):
    """Was die Waage anzeigt, solange sie verbunden ist."""

    entity_description: RoxyScaleDescription

    @property
    def available(self) -> bool:
        return self.scale.connected

    @property
    def native_value(self) -> float | None:
        if (reading := self.scale.reading) is None:
            return None
        return self.entity_description.value_fn(reading)
