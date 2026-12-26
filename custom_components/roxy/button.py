"""Taste: neue Bohnen in der Mühle, die bisherigen bleiben gespeichert."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RoxyConfigEntry
from .entity import RoxyBaristaEntity

NEW_BEANS = ButtonEntityDescription(
    key="new_beans", translation_key="new_beans", entity_category=EntityCategory.CONFIG
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoxyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([RoxyNewBeansButton(entry.runtime_data, NEW_BEANS)])


class RoxyNewBeansButton(RoxyBaristaEntity, ButtonEntity):
    """Der Barista fängt mit den Vorschlägen von vorn an."""

    async def async_press(self) -> None:
        self.coordinator.barista.async_new_beans()
