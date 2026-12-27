"""Roxy Espresso: Live-Bezugsdaten per Bluetooth LE in Home Assistant (nur lesend)."""

from __future__ import annotations

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HassJob, HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .barista import Barista
from .const import CONF_SCALE, DOMAIN
from .coordinator import RoxyCoordinator
from .dashboard import async_hide_panel, async_setup_card, async_show_panel
from .voice import async_setup_voice
from .websocket import async_setup_websocket

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TEXT,
]

type RoxyConfigEntry = ConfigEntry[RoxyCoordinator]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Sprachsteuerung und Schnittstelle der Karte anmelden."""
    async_setup_voice(hass)
    async_setup_websocket(hass)
    async_setup_card(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: RoxyConfigEntry) -> bool:
    """Integration einrichten."""
    address: str = entry.data[CONF_ADDRESS]
    if not bluetooth.async_scanner_count(hass, connectable=True):
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="no_connectable_adapter"
        )

    coordinator = RoxyCoordinator(hass, entry, address)
    await coordinator.barista.async_load()
    if coordinator.scale is None:
        _remove_scale_entities(hass, entry, address)
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(coordinator.barista.async_watch_room())
    # Erst nach den Plattformen starten, damit kein Bezug ohne Entitäten verloren geht.
    entry.async_on_unload(coordinator.async_start())
    # HA sichert die Zustände gleich beim Herunterfahren: Ein offener Bezug muss vorher zählen.
    entry.async_on_unload(
        hass.async_add_shutdown_job(HassJob(coordinator.async_stop, "roxy shutdown"))
    )
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await async_show_panel(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RoxyConfigEntry) -> bool:
    """Integration entladen und Bluetooth-Verbindung freigeben."""
    await entry.runtime_data.async_stop()
    await entry.runtime_data.barista.async_save()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: RoxyConfigEntry) -> None:
    """Gespeicherte Bezüge mit der Maschine löschen."""
    await Barista(hass, entry).async_remove()
    if not any(e.entry_id != entry.entry_id for e in hass.config_entries.async_entries(DOMAIN)):
        async_hide_panel(hass)


async def _async_options_updated(hass: HomeAssistant, entry: RoxyConfigEntry) -> None:
    """Geänderte Optionen übernehmen."""
    scale = entry.runtime_data.scale
    if entry.options.get(CONF_SCALE) != (scale and scale.address):
        hass.config_entries.async_schedule_reload(entry.entry_id)
        return
    entry.runtime_data.async_options_updated()


def _remove_scale_entities(hass: HomeAssistant, entry: RoxyConfigEntry, address: str) -> None:
    """Ohne Waage sollen ihre Entitäten nicht als „nicht verfügbar“ zurückbleiben."""
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.unique_id.startswith(f"{address}_scale_"):
            registry.async_remove(entity.entity_id)
