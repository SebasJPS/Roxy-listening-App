"""Verhalten bei Verbindungsabbrüchen, Neuladen, Temperaturschwankungen und bewegter Tasse."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from bleak.exc import BleakError
import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, STATE_OFF, STATE_ON
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.util import dt as dt_util

from custom_components.roxy.diagnostics import async_get_config_entry_diagnostics

from .common import ADDRESS, REPLAY, FakeClient, advance, async_capture_events, pump_run

COORDINATOR = "custom_components.roxy.coordinator"
BREWING = "binary_sensor.roxy_espresso_brewing"
CONNECTED = "binary_sensor.roxy_espresso_connected"
READY = "binary_sensor.roxy_espresso_ready"
HEATER = "sensor.roxy_espresso_heater_temperature"
LAST_SHOT = "sensor.roxy_espresso_last_shot"
SHOT_EVENT = "event.roxy_espresso_shot"
SHOTS = "sensor.roxy_espresso_shots"


async def _wait_for(condition: Callable[[], bool]) -> None:
    async with asyncio.timeout(1):
        while not condition():
            await asyncio.sleep(0.005)


async def _reconnect(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Verbindung bricht ab, die Integration verbindet sich neu."""
    count = len(roxy.clients)
    roxy.clients[-1].drop()
    await _wait_for(lambda: len(roxy.clients) == count + 1)
    await _wait_for(lambda: hass.states.get(CONNECTED).state == STATE_ON)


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
        roxy.clients[0].drop()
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

    with patch(f"{COORDINATOR}.establish_connection", side_effect=connect):
        roxy.clients[0].drop()
        await _wait_for(lambda: bool(sessions))
        await asyncio.sleep(0.1)
    assert len(sessions) == 1
    assert hass.states.get(CONNECTED).state == STATE_ON


async def test_lost_connection_is_released(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Ohne disconnect() behält bleak die alte Anmeldung: Jede Nachricht käme dann doppelt an."""
    await _reconnect(hass, roxy)
    assert roxy.clients[0].released


@pytest.mark.parametrize("released", [False, True])
async def test_reload_waits_for_the_disconnect(
    hass: HomeAssistant, roxy: SimpleNamespace, released: bool
) -> None:
    """Linux trennt erst nach 2 s. Bricht das Neuladen das ab, kommt danach alles doppelt an."""
    client = roxy.clients[0]
    started, finish = asyncio.Event(), asyncio.Event()

    async def slow_disconnect() -> None:
        started.set()
        await finish.wait()
        client.released = True

    client.disconnect = slow_disconnect
    async with asyncio.timeout(1):
        if released:
            roxy.entry.runtime_data.async_pause()
            await started.wait()
        reload = asyncio.create_task(hass.config_entries.async_reload(roxy.entry.entry_id))
        await started.wait()
        await asyncio.sleep(0.01)
        assert not reload.done()
        finish.set()
        assert await reload
    assert client.released


async def test_disconnects_before_clearing_the_cache(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Andersherum löscht BlueZ das Gerät unter bleak weg, und dessen D-Bus-Verbindung bleibt offen."""
    calls = []

    async def fail(self, uuid, cb) -> None:
        raise BleakError("veralteter Cache")

    async def disconnect(self) -> None:
        calls.append("disconnect")

    async def clear_cache(self) -> None:
        calls.append("clear_cache")

    roxy.clients[0].drop()
    with (
        patch.object(FakeClient, "start_notify", fail),
        patch.object(FakeClient, "clear_cache", clear_cache),
        patch.object(FakeClient, "disconnect", disconnect),
    ):
        await _wait_for(lambda: "clear_cache" in calls)
    assert calls == ["disconnect", "disconnect", "clear_cache"]  # alte und neue Verbindung


async def test_late_packets_do_not_revive_the_shot(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Freigabe mitten im Bezug: Bis die Verbindung wirklich weg ist, kommen noch Daten an."""
    client = roxy.clients[0]
    client.send(_shot(0, 0))
    client.send(_shot(20000, 25.0))
    disconnect = client.disconnect

    async def slow_disconnect() -> None:
        client.send(_shot(20400, 25.5))
        client.send(_shot(20800, 26.0))
        await disconnect()

    client.disconnect = slow_disconnect
    roxy.entry.runtime_data.async_pause()
    await hass.async_block_till_done()
    await advance(hass, 61)
    assert hass.states.get(SHOTS).state == "1"

    roxy.entry.runtime_data.async_resume()
    await _wait_for(lambda: len(roxy.clients) == 2)
    await _wait_for(lambda: hass.states.get(CONNECTED).state == STATE_ON)
    assert hass.states.get(BREWING).state == STATE_OFF
    roxy.clients[1].send(_shot(0, 0))
    roxy.clients[1].send(_shot(25000, 30.0, pump=False))
    await advance(hass, 5)
    assert hass.states.get(SHOTS).state == "2"
    assert hass.states.get(LAST_SHOT).attributes["curve"]["time_s"] == [0.0]


async def test_failed_subscription_during_a_shot_leaves_nothing_behind(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Beim Neuverbinden im Bezug kommen schon Daten, dann scheitert die zweite Anmeldung."""
    original = FakeClient.start_notify
    failing: list[FakeClient] = []

    async def start_notify(self: FakeClient, uuid: str, cb: Callable) -> None:
        await original(self, uuid, cb)
        if len(self.notify) == 2 and not failing:
            failing.append(self)
            self.send(_shot(15000, 12.0))
            raise BleakError("fehlgeschlagen")

    with patch.object(FakeClient, "start_notify", start_notify):
        roxy.clients[0].drop()
        await _wait_for(lambda: len(roxy.clients) == 3)
        await _wait_for(lambda: hass.states.get(CONNECTED).state == STATE_ON)
    assert failing
    assert hass.states.get(BREWING).state == STATE_OFF
    await advance(hass, 61)
    assert hass.states.get(SHOTS).state == "1"


def _seen(seconds_from_now: float) -> Any:
    """Die Maschine bietet sich zuletzt zu dieser Zeit zum Verbinden an."""
    return patch(
        f"{COORDINATOR}.bluetooth.async_last_service_info",
        return_value=SimpleNamespace(
            time=time.monotonic() + seconds_from_now, rssi=-60, source="proxy"
        ),
    )


@pytest.mark.parametrize("had_data", [True, False])
async def test_connection_that_died_unnoticed_is_renewed(
    hass: HomeAssistant, roxy: SimpleNamespace, had_data: bool
) -> None:
    """Keine Daten (mehr), aber die Maschine ist wieder frei: Die Trennung ging verloren."""
    with patch(f"{COORDINATOR}.SILENCE_S", 0.02), _seen(60):
        await _reconnect(hass, roxy)
        if had_data:
            roxy.clients[1].send(_temp(91))
        await _wait_for(lambda: len(roxy.clients) == 3)
        # Bleibt es auch danach still, wird nicht im Kreis neu verbunden.
        await asyncio.sleep(0.2)
    assert len(roxy.clients) == 3
    assert hass.states.get(CONNECTED).state == STATE_ON


async def test_silence_alone_does_not_end_the_connection(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Vielleicht schläft die Maschine nur: Solange sie verbunden ist, bietet sie sich nicht an."""
    with patch(f"{COORDINATOR}.SILENCE_S", 0.02), _seen(-60):
        await _reconnect(hass, roxy)
        roxy.clients[1].send(_temp(91))
        await asyncio.sleep(0.2)
    assert len(roxy.clients) == 2


async def test_connects_as_soon_as_the_machine_is_back(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Eingeschaltet während einer langen Pause zwischen zwei Versuchen."""
    attempts = 0

    async def off(*args: Any, **kwargs: Any) -> None:
        nonlocal attempts
        attempts += 1
        raise BleakError("aus")

    with patch(f"{COORDINATOR}.ADVERTISEMENT_POLL_S", 0.01):
        with patch(f"{COORDINATOR}.establish_connection", side_effect=off), _seen(-60):
            roxy.clients[0].drop()
            await _wait_for(lambda: attempts == 7)  # nächster Versuch erst in 0,64 s
        with _seen(60):
            async with asyncio.timeout(0.3):
                while len(roxy.clients) < 2:
                    await asyncio.sleep(0.005)


@pytest.mark.parametrize(
    ("had_data", "seen", "fast"), [(True, 60, True), (True, -60, False), (False, 60, False)]
)
async def test_reconnects_at_once_when_the_machine_is_still_there(
    hass: HomeAssistant, roxy: SimpleNamespace, had_data: bool, seen: float, fast: bool
) -> None:
    """Funkabriss im Bezug: Jede Sekunde fehlt in der Kurve. Ist sie aus, hat es keine Eile."""
    if had_data:
        roxy.clients[0].send(_temp(91))
    with patch(f"{COORDINATOR}.RECONNECT_MIN_S", 0.4), _seen(seen):
        roxy.clients[0].drop()
        await asyncio.sleep(0.2)
        assert (len(roxy.clients) == 2) is fast
        await _wait_for(lambda: len(roxy.clients) == 2)


async def test_subscription_without_an_answer_is_given_up(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Der Bluetooth-Dienst antwortet nie: Ohne Frist käme die Maschine bis zum Neustart nicht wieder."""
    original = FakeClient.start_notify
    stuck = []

    async def hang_once(self: FakeClient, uuid: str, cb: Callable) -> None:
        if not stuck:
            stuck.append(self)
            await asyncio.Event().wait()
        await original(self, uuid, cb)

    with (
        patch(f"{COORDINATOR}.SUBSCRIBE_TIMEOUT_S", 0.02),
        patch.object(FakeClient, "start_notify", hang_once),
    ):
        await _reconnect_twice(hass, roxy)
    assert stuck[0].released


async def test_disconnect_without_an_answer_is_given_up(
    hass: HomeAssistant, roxy: SimpleNamespace, close_stale: AsyncMock
) -> None:
    async def hang() -> None:
        await asyncio.Event().wait()

    close_stale.reset_mock()
    roxy.clients[0].disconnect = hang
    with patch("custom_components.roxy.ble.DISCONNECT_TIMEOUT_S", 0.02):
        await _reconnect(hass, roxy)
    close_stale.assert_awaited_once_with(ADDRESS)


async def test_failed_disconnect_does_not_keep_the_machine(
    hass: HomeAssistant, roxy: SimpleNamespace, close_stale: AsyncMock
) -> None:
    """Linux hielte die Verbindung sonst weiter, und die Roxy-App fände die Maschine nicht."""

    async def broken() -> None:
        raise BleakError("fehlgeschlagen")

    close_stale.reset_mock()
    roxy.clients[0].disconnect = broken
    roxy.entry.runtime_data.async_pause()
    await _wait_for(lambda: close_stale.await_count == 1)
    close_stale.assert_awaited_once_with(ADDRESS)


async def test_leftover_connection_is_closed_at_the_start(
    hass: HomeAssistant, roxy: SimpleNamespace, close_stale: AsyncMock
) -> None:
    """Nach einem Absturz von HA hält Linux die Maschine noch. Verbunden bietet sie sich nicht an."""
    close_stale.assert_awaited_once_with(ADDRESS)
    close_stale.reset_mock()
    close_stale.side_effect = BleakError("kein Bluetooth-Dienst")  # darf nichts aufhalten
    assert await hass.config_entries.async_reload(roxy.entry.entry_id)
    await _wait_for(lambda: hass.states.get(CONNECTED).state == STATE_ON)
    close_stale.assert_awaited_once_with(ADDRESS)


async def test_leftover_connection_is_closed_while_not_found(
    hass: HomeAssistant, roxy: SimpleNamespace, close_stale: AsyncMock
) -> None:
    close_stale.reset_mock()
    with (
        patch(f"{COORDINATOR}.WAIT_FOR_ADVERTISEMENT_S", 0.02),
        patch(f"{COORDINATOR}.bluetooth.async_ble_device_from_address", return_value=None),
    ):
        roxy.clients[0].drop()
        await _wait_for(lambda: close_stale.await_count >= 2)
    await _wait_for(lambda: len(roxy.clients) == 2)


async def test_late_report_of_the_old_connection_does_not_end_the_new_one(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    await _reconnect(hass, roxy)
    roxy.clients[0].disconnected_callback(roxy.clients[0])
    await asyncio.sleep(0.1)
    assert len(roxy.clients) == 2
    assert hass.states.get(CONNECTED).state == STATE_ON


async def test_link_lost_while_subscribing_keeps_the_cache(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Der Funk ist schuld, nicht der Cache. Ohne ihn dauert das nächste Verbinden nur länger."""
    original = FakeClient.start_notify
    cleared, failed = [], []

    async def lose_once(self: FakeClient, uuid: str, cb: Callable) -> None:
        if not failed:
            failed.append(self)
            self.drop()
            raise BleakError("disconnected")
        await original(self, uuid, cb)

    async def clear_cache(self: FakeClient) -> None:
        cleared.append(self)

    with (
        patch.object(FakeClient, "start_notify", lose_once),
        patch.object(FakeClient, "clear_cache", clear_cache),
    ):
        await _reconnect_twice(hass, roxy)
    assert failed and not cleared


async def _reconnect_twice(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    roxy.clients[0].drop()
    await _wait_for(lambda: len(roxy.clients) == 3)
    await _wait_for(lambda: hass.states.get(CONNECTED).state == STATE_ON)


async def test_release_for_the_app_stops_a_running_attempt(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Sonst schnappt sich HA die Maschine, sobald sie an ist, obwohl die App dran wäre."""
    started, cancelled = asyncio.Event(), asyncio.Event()

    async def pending(*args: Any, **kwargs: Any) -> None:
        started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancelled.set()
            raise

    async with asyncio.timeout(1):
        with patch(f"{COORDINATOR}.establish_connection", side_effect=pending):
            roxy.clients[0].drop()
            await started.wait()
            roxy.entry.runtime_data.async_pause()
            await cancelled.wait()
        await asyncio.sleep(0.05)
        assert len(roxy.clients) == 1
        roxy.entry.runtime_data.async_resume()
        while len(roxy.clients) < 2:
            await asyncio.sleep(0.005)


async def test_unloads_during_a_running_attempt(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    started = asyncio.Event()

    async def pending(*args: Any, **kwargs: Any) -> None:
        started.set()
        await asyncio.Event().wait()

    async with asyncio.timeout(1):
        with patch(f"{COORDINATOR}.establish_connection", side_effect=pending):
            roxy.clients[0].drop()
            await started.wait()
            loop = roxy.entry.runtime_data._task
            assert await hass.config_entries.async_unload(roxy.entry.entry_id)
    assert loop.done()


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
    roxy.clients[0].drop()
    await hass.async_block_till_done()
    assert hass.states.get(SHOTS).state == "0"  # könnte noch weiterlaufen

    freezer.tick(61)
    await advance(hass, 0)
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
    await advance(hass, 61)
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
    await advance(hass, 5)
    assert hass.states.get(SHOTS).state == "2"
    assert hass.states.get(LAST_SHOT).attributes["curve"]["time_s"] == [15.0]


async def test_new_shot_after_interrupted_one(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    roxy.clients[0].send(_shot(0, 0))
    roxy.clients[0].send(_shot(20000, 25.0))
    await _reconnect(hass, roxy)

    roxy.clients[1].send(_shot(0, 0))
    assert hass.states.get(SHOTS).state == "1"
    roxy.clients[1].send(_shot(30000, 30.0, pump=False))
    await advance(hass, 61)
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


async def test_shot_survives_shutdown_before_final_weight(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """HA sichert die Zustände gleich zu Beginn des Herunterfahrens."""
    saved: list[str] = []
    hass.bus.async_listen_once(
        EVENT_HOMEASSISTANT_STOP, callback(lambda _: saved.append(hass.states.get(SHOTS).state))
    )
    roxy.clients[0].send(_shot(0, 0))
    roxy.clients[0].send(_shot(25000, 28.7, pump=False))
    await hass.async_stop(force=True)
    assert saved == ["1"]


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
    await advance(hass, 5)
    before = hass.states.get(LAST_SHOT)
    assert before.attributes["curve"]["pressure"]

    assert await hass.config_entries.async_reload(roxy.entry.entry_id)
    await hass.async_block_till_done()
    after = hass.states.get(LAST_SHOT)
    assert after.state == before.state
    assert after.attributes == before.attributes


async def test_results_are_up_to_date_when_automations_start(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """HA startet Automationen schon beim Schreiben des auslösenden Zustands.

    Beim Ereignis und bei „Letzter Bezug“ müssen die anderen Werte deshalb schon stimmen.
    """
    seen: dict[str, tuple[str, ...]] = {}

    @callback
    def on_change(event: Event) -> None:
        if (entity_id := event.data["entity_id"]) in (SHOT_EVENT, LAST_SHOT):
            seen[entity_id] = tuple(
                hass.states.get(f"sensor.roxy_espresso_{key}").state
                for key in ("last_shot_duration", "last_shot_weight", "last_shot_max_pressure", "shots")
            )

    hass.bus.async_listen("state_changed", on_change)
    for duration, weight in ((20, 20.0), (30, 33.0)):
        roxy.clients[0].send(_shot(0, 0))
        roxy.clients[0].send(_shot(duration * 1000, weight, pump=False))
        await advance(hass, 5)
    assert seen == {
        SHOT_EVENT: ("30.0", "33.0", "6.0", "2"),
        LAST_SHOT: ("30.0", "33.0", "6.0", "2"),
    }


# ---------------------------------------------------------------------- Was als Bezug zählt


@pytest.mark.parametrize(
    ("run", "counts"),
    [
        (pump_run(7, 36), True),
        (pump_run(1.2, 36), True),  # viel zu grob gemahlen, aber Kaffee
        (pump_run(4, 160, flow=3, seconds=55), True),  # Café Crème
        (pump_run(9.8, 3, flow=0.3, seconds=40), True),  # viel zu fein, es kommt kaum etwas
        (pump_run(0.2, 0, flow=4.4, seconds=10), False),  # Spülen
        (pump_run(0.3, 150, flow=5, seconds=30), False),  # Heißwasser
        (pump_run(9.5, 0, flow=0.2, seconds=10), False),  # Rückspülen mit Blindsieb
    ],
)
async def test_only_coffee_counts_as_shot(
    hass: HomeAssistant, roxy: SimpleNamespace, run: list[str], counts: bool
) -> None:
    """Spülen, Rückspülen und Heißwasser dürfen den letzten Kaffee nicht überschreiben."""
    for line in run:
        roxy.clients[0].send(line)
    await advance(hass, 5)
    assert hass.states.get(SHOTS).state == str(int(counts))
    assert (hass.states.get(SHOT_EVENT).state != "unknown") is counts


async def test_pump_pause_does_not_split_the_shot(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Blooming: Nach dem Füllen ruht die Pumpe länger, als auf das Endgewicht gewartet wird."""
    now = 100.0
    roxy.entry.runtime_data.parser.clock = lambda: now
    roxy.clients[0].send(_shot(0, 0))
    now += 8
    roxy.clients[0].send(_shot(8000, 0, pump=False))
    await advance(hass, 5)
    assert hass.states.get(SHOTS).state == "0"
    now += 12
    roxy.clients[0].send(_shot(20000, 0))
    roxy.clients[0].send(_shot(45000, 36.0, pump=False))
    await advance(hass, 5)
    assert hass.states.get(SHOTS).state == "1"
    last = hass.states.get(LAST_SHOT)
    assert last.attributes["complete"] is True
    assert last.attributes["curve"]["time_s"] == [0.0, 20.0]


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


async def test_diagnostics_keep_the_raw_shots(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Auch wenn danach gespült wurde und viele Temperaturen kamen."""
    flush = [_shot(0, 0), _shot(3000, 0, pump=False)]
    for line in (*REPLAY, *flush, *[_temp(91)] * 50):
        roxy.clients[0].send(line)
    diagnostics = await async_get_config_entry_diagnostics(hass, roxy.entry)
    shot = [line for line in REPLAY if line.startswith("SHOT:")]
    assert diagnostics["raw_shots"] == [*shot, *flush]


@pytest.mark.parametrize(
    "key",
    ["last_shot_duration", "last_shot_weight", "last_shot_max_pressure", "last_shot_brew_temperature"],
)
async def test_shot_results_have_long_term_statistics(
    hass: HomeAssistant, roxy: SimpleNamespace, key: str
) -> None:
    """Sonst sind die Ergebnisse nach 10 Tagen aus der Historie verschwunden."""
    assert hass.states.get(f"sensor.roxy_espresso_{key}").attributes["state_class"] == "measurement"


async def test_shot_data_is_not_throttled(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    for i in range(1, 6):
        roxy.clients[0].send(_shot(i * 400, i))
        assert float(hass.states.get("sensor.roxy_espresso_weight").state) == i
