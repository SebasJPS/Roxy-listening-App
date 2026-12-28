"""Verbindungsstatus: Warum kommen gerade keine Werte an?"""

from __future__ import annotations

import asyncio
from collections.abc import Generator
from contextlib import contextmanager
from datetime import timedelta
import logging
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from bleak.exc import BleakError
from bleak_retry_connector import (
    BleakAbortedError,
    BleakConnectionError,
    BleakNotFoundError,
    BleakOutOfConnectionSlotsError,
)
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.roxy.connection import FAILURES, Connection, Status
from custom_components.roxy.diagnostics import async_get_config_entry_diagnostics

from .common import ADDRESS, FakeClient

COORDINATOR = "custom_components.roxy.coordinator"
STATUS = "sensor.roxy_espresso_connection_status"
PRESSURE = "sensor.roxy_espresso_pressure"


async def _wait_for(hass: HomeAssistant, status: str) -> dict[str, Any]:
    try:
        async with asyncio.timeout(1):
            while hass.states.get(STATUS).state != status:
                await asyncio.sleep(0.005)
    except TimeoutError:
        pytest.fail(f"{hass.states.get(STATUS).state} statt {status}")
    return dict(hass.states.get(STATUS).attributes)


@contextmanager
def _machine(
    error: Exception | None, *, seconds_ago: float | None = None
) -> Generator[None]:
    """Verbinden scheitert mit `error`. Die Maschine sendet weiter oder zuletzt vor Sekunden."""
    off = None if seconds_ago is None else time.monotonic() - seconds_ago

    def last_service_info(*args: Any, **kwargs: Any) -> SimpleNamespace:
        return SimpleNamespace(time=off or time.monotonic(), rssi=-70, source="proxy")

    with (
        patch(f"{COORDINATOR}.bluetooth.async_last_service_info", last_service_info),
        patch(f"{COORDINATOR}.ADVERTISEMENT_POLL_S", 0.01),
        patch(
            f"{COORDINATOR}.bluetooth.async_scanner_by_source",
            return_value=SimpleNamespace(name="Küche"),
        ),
        patch(f"{COORDINATOR}.establish_connection", side_effect=error),
    ):
        yield


async def test_connected(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    assert hass.states.get(STATUS).state == "connected"
    assert hass.states.get(STATUS).attributes["text"] is None


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (BleakNotFoundError("Failed to connect after 4 attempt(s): TimeoutError"), "no_answer"),
        (TimeoutError(), "no_answer"),
        (BleakAbortedError("ESP_GATT_CONN_FAIL_ESTABLISH"), "aborted"),
        (BleakOutOfConnectionSlotsError("no available connection slot"), "no_slot"),
        (BleakConnectionError("org.bluez.Error.Failed"), "failed"),
        (RuntimeError("kaputt"), "failed"),
    ],
)
async def test_failed_attempt_shows_the_reason(
    hass: HomeAssistant, roxy: SimpleNamespace, error: Exception, status: str
) -> None:
    """Die Maschine ist zu empfangen, aber die Verbindung scheitert."""
    with _machine(error):
        roxy.clients[0].drop()
        shown = await _wait_for(hass, status)
    assert shown["error"] == (str(error) or "TimeoutError")
    assert (shown["signal"], shown["adapter"]) == (-70, "Küche")
    assert shown["text"]
    assert hass.states.get(PRESSURE).state == "unavailable"


@pytest.mark.parametrize("error", [BleakNotFoundError("weg"), BleakOutOfConnectionSlotsError("x")])
async def test_switched_off_is_no_failure(
    hass: HomeAssistant,
    roxy: SimpleNamespace,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
) -> None:
    """HA kennt die Maschine nach dem Ausschalten noch minutenlang und versucht es weiter."""
    seen = []
    hass.bus.async_listen("state_changed", lambda event: seen.append(
        event.data["new_state"].state) if event.data["entity_id"] == STATUS else None)
    with _machine(error, seconds_ago=300):
        roxy.clients[0].drop()
        await _wait_for(hass, "not_found")
        await asyncio.sleep(0.1)
    await hass.async_block_till_done()
    assert set(seen) == {"not_found"}
    assert not [r for r in caplog.records if "Roxy" in r.message and r.levelno >= logging.WARNING]


async def test_switched_off_shortly_after_connecting(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Empfangen wurde sie eben noch, aber seit der Trennung nicht mehr."""
    attempts = []

    async def off(*args: Any, **kwargs: Any) -> None:
        attempts.append(hass.states.get(STATUS).state)
        raise BleakConnectionError("weg")

    with _machine(None, seconds_ago=3), patch(
        f"{COORDINATOR}.establish_connection", side_effect=off
    ):
        roxy.clients[0].drop()
        async with asyncio.timeout(1):
            while len(attempts) < 3:
                await asyncio.sleep(0.005)
    assert set(attempts) == {"not_found"}


async def test_never_received(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    with patch(f"{COORDINATOR}.bluetooth.async_ble_device_from_address", return_value=None):
        roxy.clients[0].drop()
        assert "Roxy app" in (await _wait_for(hass, "not_found"))["text"]


async def test_reason_stays_during_the_next_attempt(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Ein Versuch dauert bis zu einer Minute. So lange wäre der Grund sonst nicht zu sehen."""
    with _machine(BleakNotFoundError("weg")):
        roxy.clients[0].drop()
        await _wait_for(hass, "no_answer")
        started = asyncio.Event()

        async def pending(*args: Any, **kwargs: Any) -> None:
            started.set()
            await asyncio.Event().wait()

        with patch(f"{COORDINATOR}.establish_connection", side_effect=pending):
            async with asyncio.timeout(1):
                await started.wait()
            assert hass.states.get(STATUS).state == "no_answer"
            roxy.entry.runtime_data.async_pause()  # beendet den Versuch
            assert hass.states.get(STATUS).state == "paused"
    roxy.entry.runtime_data.async_resume()
    assert (await _wait_for(hass, "connected"))["error"] is None


async def test_ending_a_release_that_is_not_running(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    roxy.entry.runtime_data.async_resume()
    assert hass.states.get(STATUS).state == "connected"


async def test_first_attempt_shows_connecting(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    async def pending(*args: Any, **kwargs: Any) -> None:
        await asyncio.Event().wait()

    with _machine(None), patch(f"{COORDINATOR}.establish_connection", side_effect=pending):
        roxy.clients[0].drop()
        await _wait_for(hass, "connecting")
        roxy.entry.runtime_data.async_pause()


async def test_values_refused(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    async def fail(self: FakeClient, uuid: str, cb: Any) -> None:
        raise BleakError("Characteristic was not found")

    with patch.object(FakeClient, "start_notify", fail):
        roxy.clients[0].drop()
        assert "not found" in (await _wait_for(hass, "refused"))["error"]
    await _wait_for(hass, "connected")


async def test_link_lost_while_subscribing(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Das ist ein Abbruch. „Werte nicht abrufbar“ würde den Fehler bei der Maschine suchen."""

    async def lose(self: FakeClient, uuid: str, cb: Any) -> None:
        self.drop()
        raise BleakError("disconnected")

    async def connect(cls, device, name, disconnected_callback=None, **kw):
        client = FakeClient()
        client.disconnected_callback = disconnected_callback
        return client

    with (
        _machine(None),
        patch(f"{COORDINATOR}.establish_connection", side_effect=connect),
        patch.object(FakeClient, "start_notify", lose),
    ):
        roxy.clients[0].drop()
        assert (await _wait_for(hass, "aborted"))["error"] == "disconnected"


async def _interrupt(roxy: SimpleNamespace) -> None:
    """Verbindung bricht ab und kommt wieder."""
    count = len(roxy.clients)
    roxy.clients[-1].drop()
    async with asyncio.timeout(1):
        while len(roxy.clients) == count or not roxy.entry.runtime_data.connected:
            await asyncio.sleep(0.005)


@contextmanager
def _received(rssi: int) -> Generator[None]:
    """Die Maschine ist mit dieser Stärke zu empfangen."""
    with (
        patch(
            f"{COORDINATOR}.bluetooth.async_last_service_info",
            lambda *args, **kwargs: SimpleNamespace(
                time=time.monotonic(), rssi=rssi, source="proxy"
            ),
        ),
        patch(
            f"{COORDINATOR}.bluetooth.async_scanner_by_source",
            return_value=SimpleNamespace(name="Küche"),
        ),
    ):
        yield


async def test_interruptions_are_counted(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    with _received(-88):
        roxy.clients[0].send("SHOT:10;6;1.6;1.6;92;91;90;92;30.5;12;15000;0;1;0;1")
        await _interrupt(roxy)
        shown = hass.states.get(STATUS).attributes
        assert (shown["interruptions"], shown["signal"], shown["adapter"]) == (1, -88, "Küche")
        assert shown["text"] is None  # einmal kann passieren
        await _interrupt(roxy)
        await _interrupt(roxy)
    shown = hass.states.get(STATUS).attributes
    assert shown["interruptions"] == 3
    assert "3 times" in shown["text"]
    assert "−88 dBm" in shown["text"]

    seen = (await async_get_config_entry_diagnostics(hass, roxy.entry))["interruptions"]
    assert [item["brewing"] for item in seen] == [True, False, False]
    assert (seen[0]["signal"], seen[0]["adapter"]) == (-88, "Küche")
    assert 0 <= seen[0]["gap_s"] < 1

    with patch(f"{COORDINATOR}.dt_util.utcnow", return_value=dt_util.utcnow() + timedelta(hours=25)):
        roxy.entry.runtime_data.async_options_updated()
    shown = hass.states.get(STATUS).attributes
    assert (shown["interruptions"], shown["text"]) == (0, None)


async def test_interruption_lasts_until_the_values_are_back(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Ein Versuch, der beim Anmelden wieder abreißt, beendet sie nicht."""
    original = FakeClient.start_notify
    failed = []

    async def lose_once(self: FakeClient, uuid: str, cb: Any) -> None:
        if not failed:
            failed.append(self)
            await asyncio.sleep(0.3)
            self.drop()
            raise BleakError("disconnected")
        await original(self, uuid, cb)

    with patch.object(FakeClient, "start_notify", lose_once):
        await _interrupt(roxy)
    (seen,) = roxy.entry.runtime_data.interruptions
    assert failed and seen.gap_s >= 0.3


async def test_release_and_switching_off_are_no_interruptions(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    coordinator = roxy.entry.runtime_data
    coordinator.async_pause()
    await hass.async_block_till_done()
    coordinator.async_resume()
    await _wait_for(hass, "connected")
    with patch(f"{COORDINATOR}.INTERRUPTION_MAX_S", 0):  # sie war länger weg
        await _interrupt(roxy)
    assert hass.states.get(STATUS).attributes["interruptions"] == 0


async def test_failure_during_the_release_is_none(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    async def released(self: FakeClient, uuid: str, cb: Any) -> None:
        roxy.entry.runtime_data.async_pause()
        raise BleakError("getrennt")

    with patch.object(FakeClient, "start_notify", released):
        roxy.clients[0].drop()
        await _wait_for(hass, "paused")
        await asyncio.sleep(0.05)
    assert hass.states.get(STATUS).state == "paused"


async def test_connected_without_values(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    with patch(f"{COORDINATOR}.SILENCE_S", 0.02):
        roxy.clients[0].drop()
        await _wait_for(hass, "no_data")
        roxy.clients[1].send("TEMP:92;91;37;80;0")
        assert hass.states.get(STATUS).state == "connected"
        await asyncio.sleep(0.05)  # schweigt sie später, sind die letzten Werte ja da
        assert hass.states.get(STATUS).state == "connected"


async def test_unreadable_values(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Abgeschnittene Nachrichten: Verbunden, aber alle Werte bleiben unbekannt."""
    with patch(f"{COORDINATOR}.SILENCE_S", 0.02):
        roxy.clients[0].drop()
        await _wait_for(hass, "connected")
        await asyncio.sleep(0)
        while len(roxy.clients) < 2 or len(roxy.clients[1].notify) < 2:
            await asyncio.sleep(0.005)
        roxy.clients[1].send("SHOT:10;6;1.6")
        assert (await _wait_for(hass, "no_data"))["error"] == "SHOT:10;6;1.6"


async def test_one_warning_per_outage(
    hass: HomeAssistant, roxy: SimpleNamespace, caplog: pytest.LogCaptureFixture
) -> None:
    with _machine(BleakNotFoundError("weg")) as _, patch(
        f"{COORDINATOR}.RECONNECT_MAX_S", 0.01
    ):
        roxy.clients[0].drop()
        await _wait_for(hass, "no_answer")
        await asyncio.sleep(0.1)
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING and "Roxy" in r.message]
    assert len(warnings) == 1
    assert "weg" in warnings[0].message


async def test_diagnostics_tell_the_reason_without_addresses(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    with _machine(BleakNotFoundError(f"ROXY - {ADDRESS}: weg, siehe 11_22_33_44_55_66")):
        roxy.clients[0].drop()
        await _wait_for(hass, "no_answer")
        diagnostics = await async_get_config_entry_diagnostics(hass, roxy.entry)
    assert diagnostics["connection"] == {
        "status": "no_answer",
        "error": "ROXY - **: weg, siehe **",
        "signal": -70,
        "adapter": "Küche",
    }


@pytest.mark.parametrize("language", ["de", "en"])
def test_every_problem_is_explained(language: str) -> None:
    for status in FAILURES | {Status.NOT_FOUND, Status.NO_DATA}:
        assert Connection(status).text(language)


@pytest.mark.parametrize("language", ["de", "en"])
def test_frequent_interruptions_are_explained(language: str) -> None:
    """Ob Funk oder Störung, verrät die Signalstärke."""
    weak = Connection(Status.CONNECTED, signal=-88).text(language, interruptions=5)
    strong = Connection(Status.CONNECTED, signal=-60).text(language, interruptions=5)
    unknown = Connection(Status.CONNECTED).text(language, interruptions=5)
    assert "5" in weak and "−88 dBm" in weak and "USB" not in weak
    assert "5" in strong and "−60 dBm" in strong and "USB" in strong
    assert "5" in unknown and "dBm" not in unknown
    assert Connection(Status.CONNECTED).text(language, interruptions=2) is None
    # Ein aktueller Grund ist wichtiger.
    refused = Connection(Status.REFUSED)
    assert refused.text(language, interruptions=5) == refused.text(language)


def test_weak_signal_is_mentioned() -> None:
    assert "−92 dBm" in Connection(Status.NO_ANSWER, signal=-92).text("de")
    assert "dBm" not in Connection(Status.NO_ANSWER, signal=-60).text("de")
    assert "dBm" not in Connection(Status.NO_SLOT, signal=-92).text("de")
