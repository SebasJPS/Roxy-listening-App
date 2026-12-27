"""Auswahlfelder: Geschmack des letzten Bezugs, Bohnen, ihre Röstung und die Mühle."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RoxyConfigEntry
from .advice import Roast, Taste
from .barista import Barista
from .entity import RoxyBaristaEntity


@dataclass(frozen=True, kw_only=True)
class RoxySelectDescription(SelectEntityDescription):
    """Angabe für den Barista. Die erste Auswahl steht für „keine Angabe“."""

    value_fn: Callable[[Barista], str | None]
    set_fn: Callable[[Barista, str | None], None]


SELECTS: tuple[RoxySelectDescription, ...] = (
    RoxySelectDescription(
        key="taste",
        translation_key="taste",
        options=["unrated", *(taste.value for taste in Taste)],
        value_fn=lambda barista: barista.taste,
        set_fn=lambda barista, option: barista.async_rate(option and Taste(option)),
    ),
    RoxySelectDescription(
        key="roast",
        translation_key="roast",
        entity_category=EntityCategory.CONFIG,
        options=["unspecified", *(roast.value for roast in Roast)],
        value_fn=lambda barista: barista.roast,
        set_fn=lambda barista, option: barista.async_set_roast(option and Roast(option)),
    ),
)


BEANS = SelectEntityDescription(key="beans", translation_key="beans")
GRINDER = SelectEntityDescription(
    key="grinder", translation_key="grinder", entity_category=EntityCategory.CONFIG
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoxyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(
        [
            *(RoxySelect(entry.runtime_data, d) for d in SELECTS),
            RoxyBeansSelect(entry.runtime_data, BEANS),
            RoxyGrinderSelect(entry.runtime_data, GRINDER),
        ]
    )


class RoxySelect(RoxyBaristaEntity, SelectEntity):
    """Auswahlfeld des Barista."""

    entity_description: RoxySelectDescription

    @property
    def current_option(self) -> str:
        return self.entity_description.value_fn(self.coordinator.barista) or self.options[0]

    async def async_select_option(self, option: str) -> None:
        given = None if option == self.options[0] else option
        self.entity_description.set_fn(self.coordinator.barista, given)


class RoxyBeansSelect(RoxyBaristaEntity, SelectEntity):
    """Bohnen in der Mühle. Zur Wahl stehen alle, die der Barista kennt."""

    @property
    def options(self) -> list[str]:
        return list(self._names)

    @property
    def current_option(self) -> str:
        barista = self.coordinator.barista
        return barista.name(barista.current, self.hass.config.language)

    async def async_select_option(self, option: str) -> None:
        self.coordinator.barista.async_select_beans(self._names[option])

    @property
    def _names(self) -> dict[str, int]:
        barista = self.coordinator.barista
        return {barista.name(b, self.hass.config.language): b.id for b in barista.beans}


class RoxyGrinderSelect(RoxyBaristaEntity, SelectEntity):
    """Mühle, die gerade benutzt wird. Anlegen und benennen geht auf der Karte."""

    @property
    def options(self) -> list[str]:
        return list(self._names)

    @property
    def current_option(self) -> str:
        barista = self.coordinator.barista
        return barista.grinder_name(barista.grinder, self.hass.config.language)

    async def async_select_option(self, option: str) -> None:
        self.coordinator.barista.async_select_grinder(self._names[option])

    @property
    def _names(self) -> dict[str, int]:
        barista = self.coordinator.barista
        return {barista.grinder_name(g, self.hass.config.language): g.id for g in barista.grinders}
