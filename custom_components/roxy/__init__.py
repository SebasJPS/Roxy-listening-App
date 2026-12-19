"""Roxy Espresso: Live-Bezugsdaten per Bluetooth LE in Home Assistant (nur lesend)."""

from __future__ import annotations

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import DOMAIN
from .coordinator import RoxyCoordinator

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.EVENT,
    Platform.SENSOR,
    Platform.SWITCH,
]

type RoxyConfigEntry = ConfigEntry[RoxyCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: RoxyConfigEntry) -> bool:
    """Integration einrichten."""
    address: str = entry.data[CONF_ADDRESS]
    if not bluetooth.async_scanner_count(hass, connectable=True):
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="no_connectable_adapter"
        )

    coordinator = RoxyCoordinator(hass, entry, address)
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Erst nach den Plattformen starten, damit kein Bezug ohne Entitäten verloren geht.
    entry.async_on_unload(coordinator.async_start())
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RoxyConfigEntry) -> bool:
    """Integration entladen und Bluetooth-Verbindung freigeben."""
    await entry.runtime_data.async_stop()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_options_updated(hass: HomeAssistant, entry: RoxyConfigEntry) -> None:
    """Optionen werden direkt gelesen; nur die "bereit"-Schwelle braucht eine Aktualisierung."""
    entry.runtime_data._async_update_listeners()  # noqa: SLF001
