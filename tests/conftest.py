"""Test-Fixtures."""

from __future__ import annotations

from collections.abc import AsyncGenerator, Generator
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .common import setup_integration


@pytest.fixture(autouse=True)
def auto_enable(enable_custom_integrations, mock_bluetooth, hass_storage):
    """Eigene Integration laden, Bluetooth-Start in HA mocken, nichts auf die Platte schreiben."""
    yield


@pytest.fixture(autouse=True)
def close_stale() -> Generator[AsyncMock]:
    """Räumt unter Linux verwaiste Verbindungen auf: im Test nur mitzählen, für welche Adresse."""
    with patch("custom_components.roxy.ble.close_stale_connections_by_address") as mock:
        yield mock


@pytest.fixture
async def roxy(hass: HomeAssistant) -> AsyncGenerator[SimpleNamespace]:
    """Eingerichtete Integration, die nach einem Abbruch sofort neu verbindet."""
    with (
        patch("custom_components.roxy.coordinator.RECONNECT_MIN_S", 0.01),
        patch("custom_components.roxy.coordinator.RECONNECT_FAST_S", 0.01),
    ):
        entry, clients, patches = await setup_integration(hass)
        yield SimpleNamespace(entry=entry, clients=clients)
        if entry.state is ConfigEntryState.LOADED:
            assert await hass.config_entries.async_unload(entry.entry_id)
        for p in patches:
            p.stop()
