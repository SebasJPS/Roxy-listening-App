"""Testhelfer: falsche Maschine, künstliche Bezüge und die Helfer von Home Assistant."""

from __future__ import annotations

from datetime import timedelta
from inspect import signature
from pathlib import Path
from unittest.mock import MagicMock, patch

from bleak.backends.device import BLEDevice
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.roxy.const import DOMAIN, SHOT_UUID, TEMP_UUID
from custom_components.roxy.protocol import RoxyParser, ShotResult

try:  # offizielles Paket (ab HA 2026.11) oder dessen Vorgänger
    from pytest_homeassistant.common import (
        MockConfigEntry,
        async_capture_events,
        async_fire_time_changed,
        mock_restore_cache,
    )
except ImportError:
    from pytest_homeassistant_custom_component.common import (
        MockConfigEntry,
        async_capture_events,
        async_fire_time_changed,
        mock_restore_cache,
    )

__all__ = [
    "ADDRESS",
    "DEVICE",
    "REPLAY",
    "FakeClient",
    "MockConfigEntry",
    "advance",
    "async_capture_events",
    "async_fire_time_changed",
    "mock_restore_cache",
    "play",
    "pump_run",
    "setup_integration",
]

ADDRESS = "AA:BB:CC:DD:EE:FF"
REPLAY = Path(__file__).with_name("roxy_replay.txt").read_text().split()
# Ältere bleak-Versionen (HA 2025.3) verlangen zusätzlich rssi.
DEVICE = BLEDevice(
    ADDRESS, "ROXY", {}, **({"rssi": -60} if "rssi" in signature(BLEDevice).parameters else {})
)


class FakeClient:
    """Bluetooth-Verbindung zu einer Maschine, die nur sendet, was der Test vorgibt."""

    def __init__(self) -> None:
        self.is_connected = True
        self.released = False  # disconnect() aufgerufen: Erst das gibt die Verbindung frei
        self.notify: dict = {}
        self.disconnected_callback = None

    async def start_notify(self, uuid, cb):
        self.notify[uuid] = cb

    async def disconnect(self):
        self.released = True
        self.drop()

    def drop(self) -> None:
        """Verbindung bricht ab, z. B. weil die Maschine ausgeschaltet wird."""
        if self.is_connected:
            self.is_connected = False
            if self.disconnected_callback:
                self.disconnected_callback(self)

    async def clear_cache(self):
        return True

    def send(self, line: str) -> None:
        uuid = SHOT_UUID if line.startswith("SHOT") else TEMP_UUID
        self.notify[uuid](None, bytearray(line.encode()))


async def setup_integration(hass: HomeAssistant, options: dict | None = None):
    """Integration mit falscher Bluetooth-Verbindung einrichten."""
    clients: list[FakeClient] = []

    async def fake_connect(cls, device, name, disconnected_callback=None, **kw):
        c = FakeClient()
        c.disconnected_callback = disconnected_callback
        clients.append(c)
        return c

    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=ADDRESS, data={CONF_ADDRESS: ADDRESS}, options=options or {}
    )
    entry.add_to_hass(hass)
    patches = [
        patch("custom_components.roxy.bluetooth.async_scanner_count", return_value=1),
        patch("custom_components.roxy.coordinator.bluetooth.async_ble_device_from_address", return_value=DEVICE),
        patch("custom_components.roxy.coordinator.bluetooth.async_register_callback", return_value=MagicMock()),
        patch("custom_components.roxy.coordinator.establish_connection", side_effect=fake_connect),
    ]
    for p in patches:
        p.start()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry, clients, patches


async def advance(hass: HomeAssistant, seconds: float) -> None:
    """Zeitgeber auslösen, die in den nächsten Sekunden fällig sind."""
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


def pump_run(
    pressure: float,
    weight: float = 35,
    *,
    flow: float = 1.6,
    flow_target: float | None = None,
    seconds: int = 25,
    target: float = 36,
    temp: float = 92,
) -> list[str]:
    """Nachrichten eines Pumpenlaufs mit gleichbleibendem Druck; das Gewicht steigt gleichmäßig."""
    lines = [
        f"SHOT:10;{pressure};{flow_target or flow};{flow};{temp};91;90;{temp - 0.5};{target};"
        f"{weight * t / seconds};{t * 1000};0;1;0;1"
        for t in range(seconds + 1)
    ]
    end = f"SHOT:0;0;0;0;{temp};91;90;{temp};{target};{weight};{seconds * 1000 + 400};0;0;3;0"
    return [*lines, end]


def play(lines: list[str]) -> ShotResult:
    """Nachrichten eines Pumpenlaufs auswerten."""
    parser = RoxyParser()
    for line in lines:
        parser.feed(line)
    assert parser.last_shot is not None
    return parser.last_shot
