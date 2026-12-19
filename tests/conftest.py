"""Test-Fixtures."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable(enable_custom_integrations, mock_bluetooth):
    """Eigene Integration laden und Bluetooth-Start in HA mocken."""
    yield
