"""Karte und Eintrag in der Seitenleiste."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.components import frontend
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.roxy.dashboard import PANEL

from .common import setup_integration


@pytest.fixture
async def web(hass: HomeAssistant) -> None:
    """Webserver und Oberfläche; deren Paket ist groß und fehlt in den Tests."""
    assert await async_setup_component(hass, "http", {})
    hass.data[frontend.DATA_EXTRA_MODULE_URL] = frontend.UrlManager(lambda *_: None, [])
    hass.config.components.add("frontend")


@pytest.fixture
async def roxy(hass: HomeAssistant, web: None) -> AsyncGenerator[SimpleNamespace]:
    entry, clients, patches = await setup_integration(hass)
    yield SimpleNamespace(entry=entry, clients=clients)
    if entry.state is ConfigEntryState.LOADED:
        await hass.config_entries.async_unload(entry.entry_id)
    for p in patches:
        p.stop()


def _panels(hass: HomeAssistant) -> dict[str, Any]:
    return hass.data.get(frontend.DATA_PANELS, {})


async def test_card_is_served(hass: HomeAssistant, roxy: SimpleNamespace, hass_client_no_auth: Any) -> None:
    (url,) = hass.data[frontend.DATA_EXTRA_MODULE_URL].urls
    assert url.startswith("/roxy/roxy-barista-card.js?v=")
    response = await (await hass_client_no_auth()).get(url)
    assert response.status == 200
    assert "javascript" in response.headers["Content-Type"]
    assert "customElements.define" in await response.text()


async def test_sidebar(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    panel = _panels(hass)[PANEL].to_response()
    assert panel["title"] == "Roxy"
    assert panel["require_admin"] is False
    (url,) = hass.data[frontend.DATA_EXTRA_MODULE_URL].urls
    assert panel["config"]["_panel_custom"]["module_url"] == url
    assert panel["config"]["_panel_custom"]["embed_iframe"] is False


async def test_sidebar_survives_reload_but_not_removal(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    before = _panels(hass)[PANEL]
    assert await hass.config_entries.async_reload(roxy.entry.entry_id)
    assert _panels(hass)[PANEL] is before
    await hass.config_entries.async_remove(roxy.entry.entry_id)
    assert PANEL not in _panels(hass)


async def test_sidebar_returns_with_the_machine(hass: HomeAssistant, web: None) -> None:
    for _ in range(2):
        entry, _clients, patches = await setup_integration(hass)
        try:
            assert PANEL in _panels(hass)
            await hass.config_entries.async_remove(entry.entry_id)
            assert PANEL not in _panels(hass)
        finally:
            for p in patches:
                p.stop()


async def test_works_without_the_frontend(hass: HomeAssistant) -> None:
    with patch("homeassistant.components.frontend.async_register_built_in_panel") as register:
        entry, _clients, patches = await setup_integration(hass)
        assert not register.called
        await hass.config_entries.async_remove(entry.entry_id)
    for p in patches:
        p.stop()
