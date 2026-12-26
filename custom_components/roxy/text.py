"""Textfeld: Name der Bohnen, die gerade in der Mühle sind."""

from __future__ import annotations

from homeassistant.components.text import TextEntity, TextEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RoxyConfigEntry
from .barista import MAX_NAME, NameTaken
from .const import DOMAIN
from .entity import RoxyBaristaEntity

BEANS_NAME = TextEntityDescription(
    key="beans_name",
    translation_key="beans_name",
    entity_category=EntityCategory.CONFIG,
    native_max=MAX_NAME,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoxyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([RoxyBeansName(entry.runtime_data, BEANS_NAME)])


class RoxyBeansName(RoxyBaristaEntity, TextEntity):
    """Umbenennen; leer heißen sie wieder „Bohnen 1“."""

    @property
    def native_value(self) -> str:
        barista = self.coordinator.barista
        return barista.name(barista.current, self.hass.config.language)

    async def async_set_value(self, value: str) -> None:
        barista = self.coordinator.barista
        try:
            barista.async_update_beans(barista.current.id, name=value)
        except NameTaken as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="beans_name_taken",
                translation_placeholders={"name": value},
            ) from err
