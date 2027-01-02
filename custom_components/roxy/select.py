"""Auswahlfelder: Geschmack des letzten Bezugs, Bohnen, ihre Röstung und die Mühle."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import voluptuous as vol

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RoxyConfigEntry
from .advice import Roast, Taste
from .barista import Barista
from .const import DOMAIN
from .entity import RoxyBaristaEntity

TASTE_OPTIONS = ["unrated", *(taste.value for taste in Taste)]


@dataclass(frozen=True, kw_only=True)
class RoxySelectDescription(SelectEntityDescription):
    """Angabe für den Barista. Die erste Auswahl steht für „keine Angabe“."""

    value_fn: Callable[[Barista], str | None]
    set_fn: Callable[[Barista, str | None], None]


SELECTS: tuple[RoxySelectDescription, ...] = (
    RoxySelectDescription(
        key="taste",
        translation_key="taste",
        options=TASTE_OPTIONS,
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
PROFILE = SelectEntityDescription(key="profile", translation_key="profile")
GRINDER = SelectEntityDescription(
    key="grinder", translation_key="grinder", entity_category=EntityCategory.CONFIG
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoxyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    entity_platform.async_get_current_platform().async_register_entity_service(
        "rate_shot",
        {vol.Required("shot_id"): _shot_id, vol.Required("taste"): vol.In(TASTE_OPTIONS)},
        _async_rate_shot,
    )
    async_add_entities(
        [
            *(RoxySelect(entry.runtime_data, d) for d in SELECTS),
            RoxyBeansSelect(entry.runtime_data, BEANS),
            RoxyProfileSelect(entry.runtime_data, PROFILE),
            RoxyGrinderSelect(entry.runtime_data, GRINDER),
        ]
    )


def _shot_id(value: object) -> int:
    """Keine Rundung auf eine andere ID und kein True als Bezug 1."""
    if type(value) is not int or value < 1:
        raise vol.Invalid("Expected a positive shot ID")
    return value


@callback
def _async_rate_shot(entity: RoxyBaristaEntity, call: ServiceCall) -> None:
    """Wie auf dem Dashboard gelten die Rechte des Geschmacksfelds und die ID der Tasse."""
    if entity.entity_description.key != "taste":
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_taste")
    taste = call.data["taste"]
    try:
        entity.coordinator.barista.async_rate(
            None if taste == "unrated" else Taste(taste), shot_id=call.data["shot_id"]
        )
    except KeyError as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="unknown_shot"
        ) from err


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


class RoxyProfileSelect(RoxyBaristaEntity, SelectEntity):
    """Brühprofil für die aktuell ausgewählte Sorte."""

    @property
    def options(self) -> list[str]:
        return list(self._names)

    @property
    def current_option(self) -> str:
        return self.coordinator.barista.profile.label(self.hass.config.language)

    async def async_select_option(self, option: str) -> None:
        barista = self.coordinator.barista
        barista.async_select_beans(barista.current.id, self._names[option])

    @property
    def _names(self) -> dict[str, int]:
        profiles = self.coordinator.barista.current.profiles
        return {p.label(self.hass.config.language): p.id for p in profiles}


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
