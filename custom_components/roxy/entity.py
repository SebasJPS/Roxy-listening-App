"""Gemeinsame Basis der Roxy-Entitäten."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription

from .coordinator import RoxyCoordinator
from .scale import Scale


class RoxyEntity(Entity):
    """Entität, die bei jeder Datenänderung der Roxy aktualisiert wird."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: RoxyCoordinator, description: EntityDescription) -> None:
        self.coordinator = coordinator
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.address}_{description.key}"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, coordinator.address)},
            name="Roxy Espresso",
            model="Roxy Espresso",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.coordinator.async_add_listener(self._handle_update))

    def _handle_update(self) -> None:
        self.async_write_ha_state()


class RoxyBaristaEntity(RoxyEntity):
    """Entität des Barista. Sie gilt auch, wenn die Maschine aus ist."""

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.barista.async_add_listener(self.async_write_ha_state)
        )

    def _handle_update(self) -> None:
        """Nur schreiben, wenn sich beim Barista etwas ändert, nicht bei jedem Datenpaket."""


class RoxyScaleEntity(RoxyEntity):
    """Entität der Waage. Es gibt sie nur, wenn eine ausgewählt ist."""

    def __init__(
        self, coordinator: RoxyCoordinator, scale: Scale, description: EntityDescription
    ) -> None:
        super().__init__(coordinator, description)
        self.scale = scale

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.scale.async_add_listener(self.async_write_ha_state))

    def _handle_update(self) -> None:
        """Nur schreiben, wenn sich bei der Waage etwas ändert."""
