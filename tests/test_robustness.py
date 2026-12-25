"""Verhalten bei Verbindungsabbrüchen, Neuladen, Temperaturschwankungen und bewegter Tasse."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Callable
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_fire_time_changed,
)

from .test_init import REPLAY, FakeClient, _setup

CONNECTED = "binary_sensor.roxy_espresso_connected"
READY = "binary_sensor.roxy_espresso_ready"
HEATER = "sensor.roxy_espresso_heater_temperature"
LAST_SHOT = "sensor.roxy_espresso_last_shot"
SHOTS = "sensor.roxy_espresso_shots"


@pytest.fixture
async def roxy(hass: HomeAssistant) -> AsyncGenerator[SimpleNamespace]:
    """Eingerichtete Integration, die nach einem Abbruch sofort neu verbindet."""
    with patch("custom_components.roxy.coordinator.RECONNECT_MIN_S", 0.01):
        entry, clients, patches = await _setup(hass)
        yield SimpleNamespace(entry=entry, clients=clients)
        if entry.state is ConfigEntryState.LOADED:
            assert await hass.config_entries.async_unload(entry.entry_id)
        for p in patches:
            p.stop()


async def _wait_for(condition: Callable[[], bool]) -> None:
    async with asyncio.timeout(1):
        while not condition():
            await asyncio.sleep(0.005)


async def _reconnect(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Verbindung bricht ab, die Integration verbindet sich neu."""
    count = len(roxy.clients)
    await roxy.clients[-1].disconnect()
    await _wait_for(lambda: len(roxy.clients) == count + 1)
    await _wait_for(lambda: hass.states.get(CONNECTED).state == STATE_ON)


async def _advance(hass: HomeAssistant, seconds: float) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


def _shot(time_ms: int, weight: float, *, pump: bool = True) -> str:
    pressure = "10;6;1.6;1.6" if pump else "0;0;0;0"
    return f"SHOT:{pressure};92;91;90;92;30.5;{weight};{time_ms};0;{int(pump)};0;1"


def _temp(heater: float, brew: float = 80) -> str:
    return f"TEMP:92;{heater};37;{brew};0"


# ---------------------------------------------------------------------- Verbindung


@pytest.mark.parametrize("error", [EOFError(), AttributeError(), KeyError("x"), RuntimeError()])
async def test_reconnects_after_any_error(
    hass: HomeAssistant, roxy: SimpleNamespace, error: Exception
) -> None:
    original = FakeClient.start_notify
    errors = [error]

    async def fail_once(self, uuid, cb):
        if errors:
            raise errors.pop()
        await original(self, uuid, cb)

    with patch.object(FakeClient, "start_notify", fail_once):
        await roxy.clients[0].disconnect()
        await _wait_for(lambda: len(roxy.clients) == 3)
        await _wait_for(lambda: hass.states.get(CONNECTED).state == STATE_ON)


async def test_unloads_when_disconnect_fails(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    async def broken_disconnect() -> None:
        raise EOFError

    roxy.clients[0].disconnect = broken_disconnect
    assert await hass.config_entries.async_unload(roxy.entry.entry_id)


async def test_failed_attempt_does_not_end_next_session(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Der Abbruch eines Fehlversuchs darf die danach geglückte Verbindung nicht beenden."""
    sessions = []

    async def connect(cls, device, name, disconnected_callback=None, **kw):
        client = FakeClient()
        disconnected_callback(client)  # erster Versuch bricht ab, der zweite klappt
        client.disconnected_callback = disconnected_callback
        sessions.append(client)
        return client

    with patch("custom_components.roxy.coordinator.establish_connection", side_effect=connect):
        await roxy.clients[0].disconnect()
        await _wait_for(lambda: bool(sessions))
        await asyncio.sleep(0.1)
    assert len(sessions) == 1
    assert hass.states.get(CONNECTED).state == STATE_ON


# ---------------------------------------------------------------------- Bereit


async def test_ready_stays_on_during_shot(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    for line in REPLAY:
        roxy.clients[0].send(line)
        assert hass.states.get(READY).state == STATE_ON, line


async def test_ready_has_hysteresis(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    states = []
    for heater in (90.0, 91.0, 90.0, 85.0, 90.0, 90.6):
        roxy.clients[0].send(_temp(heater))
        states.append(hass.states.get(READY).state)
    assert states == [STATE_OFF, STATE_ON, STATE_ON, STATE_OFF, STATE_OFF, STATE_ON]


async def test_ready_threshold_applies_immediately(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    roxy.clients[0].send(_temp(91.0))
    assert hass.states.get(READY).state == STATE_ON
    hass.config_entries.async_update_entry(roxy.entry, options={"ready_delta": 0.5})
    await hass.async_block_till_done()
    assert hass.states.get(READY).state == STATE_OFF


# ---------------------------------------------------------------------- Bezug geht nicht verloren


async def test_interrupted_shot_is_counted(
    hass: HomeAssistant, roxy: SimpleNamespace, freezer: FrozenDateTimeFactory
) -> None:
    roxy.clients[0].send(_shot(0, 0))
    roxy.clients[0].send(_shot(20000, 25.0))
    interrupted_at = dt_util.utcnow().replace(microsecond=0)
    await roxy.clients[0].disconnect()
    await hass.async_block_till_done()
    assert hass.states.get(SHOTS).state == "0"  # könnte noch weiterlaufen

    freezer.tick(61)
    await _advance(hass, 0)
    assert hass.states.get(SHOTS).state == "1"
    last = hass.states.get(LAST_SHOT)
    assert dt_util.parse_datetime(last.state) == interrupted_at
    assert last.attributes["duration_s"] == 20.0
    assert last.attributes["weight_g"] == 25.0
    assert last.attributes["complete"] is False


async def test_shot_continues_after_reconnect(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    now = 100.0
    roxy.entry.runtime_data.parser.clock = lambda: now
    roxy.clients[0].send(_shot(0, 0))
    roxy.clients[0].send(_shot(10000, 8.0))
    now += 6  # Bluetooth merkt den Abbruch erst nach einigen Sekunden
    await _reconnect(hass, roxy)
    now += 2

    roxy.clients[1].send(_shot(18000, 20.0))
    roxy.clients[1].send(_shot(25000, 28.7, pump=False))
    await _advance(hass, 61)
    assert hass.states.get(SHOTS).state == "1"
    last = hass.states.get(LAST_SHOT)
    assert last.attributes["duration_s"] == 25.0
    assert last.attributes["complete"] is True
    assert last.attributes["curve"]["time_s"] == [0.0, 10.0, 18.0]


async def test_other_shot_after_reconnect_is_not_merged(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Während der Trennung endet der Bezug und ein neuer läuft beim Verbinden schon 15 s."""
    now = 100.0
    roxy.entry.runtime_data.parser.clock = lambda: now
    roxy.clients[0].send(_shot(0, 0))
    roxy.clients[0].send(_shot(10000, 8.0))
    await _reconnect(hass, roxy)
    now += 40

    roxy.clients[1].send(_shot(15000, 12.0))
    assert hass.states.get(SHOTS).state == "1"
    assert hass.states.get(LAST_SHOT).attributes["complete"] is False
    roxy.clients[1].send(_shot(28000, 30.0, pump=False))
    await _advance(hass, 5)
    assert hass.states.get(SHOTS).state == "2"
    assert hass.states.get(LAST_SHOT).attributes["curve"]["time_s"] == [15.0]


async def test_new_shot_after_interrupted_one(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    roxy.clients[0].send(_shot(0, 0))
    roxy.clients[0].send(_shot(20000, 25.0))
    await _reconnect(hass, roxy)

    roxy.clients[1].send(_shot(0, 0))
    assert hass.states.get(SHOTS).state == "1"
    roxy.clients[1].send(_shot(30000, 30.0, pump=False))
    await _advance(hass, 61)
    assert hass.states.get(SHOTS).state == "2"
    assert hass.states.get(LAST_SHOT).attributes["curve"]["time_s"] == [0.0]


async def test_shot_survives_reload_before_final_weight(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    roxy.clients[0].send(_shot(0, 0))
    roxy.clients[0].send(_shot(25000, 28.7, pump=False))
    assert await hass.config_entries.async_reload(roxy.entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SHOTS).state == "1"


async def test_finished_shot_counts_when_machine_disconnects(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Maschine direkt nach dem Bezug ausgeschaltet: zählt sofort und als vollständig."""
    roxy.clients[0].send(_shot(0, 0))
    roxy.clients[0].send(_shot(25000, 28.7, pump=False))
    await _reconnect(hass, roxy)
    assert hass.states.get(SHOTS).state == "1"
    assert hass.states.get(LAST_SHOT).attributes["complete"] is True


async def test_shot_details_survive_reload(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    for line in REPLAY:
        roxy.clients[0].send(line)
    await _advance(hass, 5)
    before = hass.states.get(LAST_SHOT)
    assert before.attributes["curve"]["pressure"]

    assert await hass.config_entries.async_reload(roxy.entry.entry_id)
    await hass.async_block_till_done()
    after = hass.states.get(LAST_SHOT)
    assert after.state == before.state
    assert after.attributes == before.attributes


# ---------------------------------------------------------------------- Datenmenge


async def test_idle_temperatures_are_throttled(
    hass: HomeAssistant, roxy: SimpleNamespace, freezer: FrozenDateTimeFactory
) -> None:
    changes = async_capture_events(hass, "state_changed")

    def heater_changes() -> list[str]:
        return [e.data["new_state"].state for e in changes if e.data["entity_id"] == HEATER]

    for i in range(5):  # Leerlauf: alle 2 s ein leicht anderer Wert
        roxy.clients[0].send(_temp(91.0 + i / 10))
        freezer.tick(2)
    await hass.async_block_till_done()
    assert heater_changes() == ["91.0"]

    freezer.tick(15)
    roxy.clients[0].send(_temp(91.5))
    await hass.async_block_till_done()
    assert heater_changes() == ["91.0", "91.5"]


async def test_shot_data_is_not_throttled(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    for i in range(1, 6):
        roxy.clients[0].send(_shot(i * 400, i))
        assert float(hass.states.get("sensor.roxy_espresso_weight").state) == i
