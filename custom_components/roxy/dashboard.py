"""Barista-Karte ausliefern und als Eintrag „Roxy“ in die Seitenleiste stellen.

Die Karte lädt Home Assistant selbst, sie muss nicht als Ressource eingetragen werden.
"""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.setup import async_when_setup
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

PANEL = DOMAIN  # Adresse im Browser: /roxy
CARD = Path(__file__).parent / "frontend" / "roxy-barista-card.js"
CARD_URL = f"/{DOMAIN}/{CARD.name}"

_MODULE_URL: HassKey[str] = HassKey(f"{DOMAIN}_card_url")
_SHOWN: HassKey[bool] = HassKey(f"{DOMAIN}_panel_shown")


@callback
def async_setup_card(hass: HomeAssistant) -> None:
    """Karte bereitstellen, sobald die Oberfläche läuft. Ohne sie wird auch keine gebraucht."""

    async def register(hass: HomeAssistant, _component: str) -> None:
        content = await hass.async_add_executor_job(CARD.read_bytes)
        await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(CARD))])
        # Browser behalten die Datei einen Monat lang. Nach einem Update ändert sich die Adresse.
        url = hass.data[_MODULE_URL] = f"{CARD_URL}?v={sha256(content).hexdigest()[:12]}"
        frontend.add_extra_js_url(hass, url)
        if hass.config_entries.async_entries(DOMAIN):
            await async_show_panel(hass)

    async_when_setup(hass, "frontend", register)


async def async_show_panel(hass: HomeAssistant) -> None:
    """Eintrag in der Seitenleiste, einer für alle Maschinen."""
    if _MODULE_URL not in hass.data or hass.data.get(_SHOWN):
        return
    hass.data[_SHOWN] = True
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL,
        webcomponent_name="roxy-barista-panel",
        sidebar_title="Roxy",
        sidebar_icon="mdi:coffee",
        module_url=hass.data[_MODULE_URL],
    )


@callback
def async_hide_panel(hass: HomeAssistant) -> None:
    if hass.data.pop(_SHOWN, False):
        frontend.async_remove_panel(hass, PANEL)
