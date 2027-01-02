"""Waage von BOOKOO: Nachrichten lesen, auswählen, verbinden, anzeigen."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Callable
import json
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from bleak.exc import BleakError
import pytest
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from custom_components.roxy.bookoo import (
    ESPRESSO_MONITOR_UUID,
    SERVICE_UUID,
    WEIGHT_UUID,
    Reading,
    is_scale,
    parse,
)
from custom_components.roxy.const import DOMAIN
from custom_components.roxy.diagnostics import async_get_config_entry_diagnostics

from .common import ADDRESS, FakeClient, MockConfigEntry, setup_integration

SCALE_ADDRESS = "11:22:33:44:55:66"
OTHER_ADDRESS = "AA:BB:CC:DD:EE:00"
SCALE = "custom_components.roxy.scale"
WEIGHT = "sensor.roxy_espresso_scale_weight"
FLOW = "sensor.roxy_espresso_scale_flow"
TIMER = "sensor.roxy_espresso_scale_timer"
BATTERY = "sensor.roxy_espresso_scale_battery"
CONNECTED = "binary_sensor.roxy_espresso_scale_connected"
SWITCH = "switch.roxy_espresso_release_for_roxy_app"


def frame(
    weight: float = 0, flow: float = 0, timer: float = 0, battery: int = 85, kind: int = 0x0B
) -> bytearray:
    """Messwert-Nachricht, Aufbau nach dem Protokoll von BOOKOO."""
    data = bytearray([0x03, kind])
    data += round(timer * 1000).to_bytes(3, "big") + b"\x01"
    data += (b"-" if weight < 0 else b"+") + round(abs(weight) * 100).to_bytes(3, "big")
    data += (b"-" if flow < 0 else b"+") + round(abs(flow) * 100).to_bytes(2, "big")
    data += bytes([battery, 0, 50, 2, 1, 0])
    checksum = 0
    for byte in data:
        checksum ^= byte
    return data + bytes([checksum])


# ---------------------------------------------------------------------- Nachrichten


def test_reading() -> None:
    # Von Hand nach der Tabelle im Protokoll: 24,9 s, +28,73 g, +1,42 g/s, Akku 85 %
    data = bytes.fromhex("030b00614401 2b000b39 2b008e 55 0032 02 01 00 f4".replace(" ", ""))
    assert parse(data) == Reading(weight=28.73, flow=1.42, timer=24.9, battery=85)
    assert bytes(frame(28.73, 1.42, 24.9)) == data


def test_negative_and_large_values() -> None:
    """Ohne die leere Tasse steht nach dem Tarieren ihr Gewicht mit Minus da."""
    assert parse(frame(-312.5, -0.4)) == Reading(weight=-312.5, flow=-0.4, timer=0, battery=85)
    assert parse(frame(1999.9)).weight == 1999.9


@pytest.mark.parametrize("battery", [0, 101, 255])
def test_battery_not_reported(battery: int) -> None:
    assert parse(frame(battery=battery)).battery is None


@pytest.mark.parametrize(
    "data",
    [
        b"",
        frame()[:-1],
        frame() + b"\x00",
        bytes(frame()[:-1]) + bytes([frame()[-1] ^ 1]),  # Prüfsumme falsch
        frame(kind=0x0F),  # Pulvergewicht der Ultra
        frame(kind=0x0D),
    ],
)
def test_other_messages_are_ignored(data: bytes) -> None:
    assert parse(data) is None


@pytest.mark.parametrize(
    ("name", "uuids", "expected"),
    [
        ("BOOKOO_SC 123456", [SERVICE_UUID], True),
        ("BOOKOO_SC_U 246641", [], True),
        ("bookoo themis", [SERVICE_UUID], True),
        ("", [SERVICE_UUID], False),  # den Dienst 0FFE nutzen auch andere Geräte
        ("BOOKOO_EM 1234", [ESPRESSO_MONITOR_UUID], False),  # Drucksensor
        ("BOOKOO_EM 1234", [], False),
        ("BOOKOO MT80", ["0000ffff-0000-1000-8000-00805f9b34fb"], False),  # Mühle
        ("ROXY", [], False),
    ],
)
def test_which_devices_are_scales(name: str, uuids: list[str], expected: bool) -> None:
    assert is_scale(name, uuids) is expected


# ---------------------------------------------------------------------- Auswahl


def _seen(*names: str) -> Any:
    infos = [
        SimpleNamespace(name=name, address=f"{SCALE_ADDRESS[:-1]}{i}", service_uuids=[SERVICE_UUID])
        for i, name in enumerate(names)
    ]
    return patch(
        "custom_components.roxy.config_flow.async_discovered_service_info", return_value=infos
    )


async def _open_scale_step(hass: HomeAssistant, entry: Any) -> dict[str, Any]:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "scale"}
    )


def _choices(result: dict[str, Any]) -> list[str]:
    (field,) = result["data_schema"].schema.values()
    return [option["value"] for option in field.config["options"]]


async def test_choose_and_remove_the_scale(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    hass.config_entries.async_update_entry(roxy.entry, options={"dose_g": 20})
    with _seen("BOOKOO_SC 123456", "ROXY"):
        result = await _open_scale_step(hass, roxy.entry)
        address = f"{SCALE_ADDRESS[:-1]}0"
        assert _choices(result) == ["none", address]
        (key,) = result["data_schema"].schema
        assert key.default() == address  # die einzige gefundene ist vorgewählt
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"scale": address}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert roxy.entry.options == {"dose_g": 20, "scale": address}
    await hass.async_block_till_done()
    assert hass.states.get(CONNECTED).state == "off"
    assert hass.states.get(WEIGHT).state == "unavailable"

    with _seen():  # Waage gerade aus: Sie bleibt trotzdem wählbar
        result = await _open_scale_step(hass, roxy.entry)
        assert _choices(result) == ["none", address]
        await hass.config_entries.options.async_configure(result["flow_id"], {"scale": "none"})
    await hass.async_block_till_done()
    assert roxy.entry.options == {"dose_g": 20}
    assert hass.states.get(CONNECTED) is None
    assert not [e for e in er.async_get(hass).entities if "scale" in e]


async def test_no_scale_found(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    scan = AsyncMock()
    with (
        _seen("ROXY"),
        patch("homeassistant.components.bluetooth.async_request_active_scan", scan, create=True),
    ):
        result = await _open_scale_step(hass, roxy.entry)
    scan.assert_awaited_once()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_scale_found"


# ---------------------------------------------------------------------- Verbindung


class FakeScale(FakeClient):
    def show(self, *args: Any, **kwargs: Any) -> None:
        self.notify[WEIGHT_UUID](None, frame(*args, **kwargs))


@pytest.fixture
async def scale(hass: HomeAssistant) -> AsyncGenerator[SimpleNamespace]:
    """Roxy mit ausgewählter Waage, die eingeschaltet ist."""
    world = SimpleNamespace(on=True, error=None, clients=[], attempts=0, wait=None, seen=0.0)

    def last_service_info(_hass: Any, address: str, **kwargs: Any) -> SimpleNamespace | None:
        if address != SCALE_ADDRESS:
            return None
        if world.on:  # HA kennt auch eine ausgeschaltete Waage noch minutenlang.
            world.seen = time.monotonic()
        return SimpleNamespace(time=world.seen, rssi=-60, source="proxy")

    async def connect(cls: Any, device: Any, name: str, disconnected_callback: Any = None, **kw: Any):
        world.attempts += 1
        if world.wait is not None:
            await world.wait.wait()
        if world.error is not None:
            raise world.error
        client = FakeScale()
        client.disconnected_callback = disconnected_callback
        world.clients.append(client)
        return client

    with (
        patch(f"{SCALE}.bluetooth.async_last_service_info", last_service_info),
        patch(f"{SCALE}.establish_connection", connect),
        patch(f"{SCALE}.SCALE_POLL_S", 0.005),
        patch(f"{SCALE}.RECONNECT_MIN_S", 0.005),
        patch(f"{SCALE}.SCALE_UPDATE_S", 0),
    ):
        entry, world.roxy, patches = await setup_integration(hass, {"scale": SCALE_ADDRESS})
        world.entry = entry
        yield world
        assert await hass.config_entries.async_unload(entry.entry_id)
        for p in patches:
            p.stop()


async def _until(condition: Callable[[], Any]) -> None:
    async with asyncio.timeout(2):
        while not condition():
            await asyncio.sleep(0.002)


def _is(hass: HomeAssistant, entity_id: str, state: str) -> Callable[[], bool]:
    return lambda: hass.states.get(entity_id).state == state


async def test_values(hass: HomeAssistant, scale: SimpleNamespace) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    assert hass.states.get(WEIGHT).state == "unknown"
    scale.clients[0].show(28.73, 1.42, 24.94, 85)
    assert hass.states.get(WEIGHT).state == "28.7"
    assert hass.states.get(FLOW).state == "1.4"
    assert hass.states.get(TIMER).state == "24.9"
    assert hass.states.get(BATTERY).state == "85"
    scale.clients[0].show(-0.04, battery=0)
    assert hass.states.get(WEIGHT).state == "0.0"  # nicht „-0.0“
    assert hass.states.get(BATTERY).state == "85"  # nicht gemeldet: letzter Wert gilt


async def test_the_machine_does_not_depend_on_the_scale(
    hass: HomeAssistant, scale: SimpleNamespace
) -> None:
    scale.error = BleakError("kaputt")
    await _until(lambda: scale.clients or scale.attempts > 2)
    scale.roxy[0].send("TEMP:92.00;91.34;37.23;78.81;0")
    assert hass.states.get("binary_sensor.roxy_espresso_connected").state == "on"
    assert hass.states.get("sensor.roxy_espresso_heater_temperature").state == "91.34"


async def test_subscription_without_an_answer_is_given_up(
    hass: HomeAssistant, scale: SimpleNamespace, close_stale: AsyncMock
) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    close_stale.assert_any_await(SCALE_ADDRESS)
    original = FakeScale.start_notify
    stuck = []

    async def hang_once(self: FakeScale, uuid: str, cb: Callable) -> None:
        if not stuck:
            stuck.append(self)
            await asyncio.Event().wait()
        await original(self, uuid, cb)

    with (
        patch(f"{SCALE}.SUBSCRIBE_TIMEOUT_S", 0.02),
        patch.object(FakeScale, "start_notify", hang_once),
    ):
        scale.clients[0].drop()
        await _until(lambda: len(scale.clients) == 3)
        await _until(_is(hass, CONNECTED, "on"))
    scale.clients[1].disconnected_callback(scale.clients[1])  # verspätet
    await asyncio.sleep(0.05)
    assert len(scale.clients) == 3


async def test_off_and_on_again(hass: HomeAssistant, scale: SimpleNamespace) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    scale.clients[0].show(28.7)
    scale.on = False
    scale.clients[0].drop()
    await _until(_is(hass, CONNECTED, "off"))
    assert hass.states.get(WEIGHT).state == "unavailable"
    await asyncio.sleep(0.05)
    assert scale.attempts == 1  # ausgeschaltet: keine vergeblichen Versuche
    assert scale.clients[0].released

    scale.on = True
    await _until(_is(hass, CONNECTED, "on"))
    assert hass.states.get(WEIGHT).state == "unknown"  # nicht der alte Wert


async def test_failure_is_shown_and_retried(hass: HomeAssistant, scale: SimpleNamespace) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    scale.error = BleakError(f"dev_{SCALE_ADDRESS.replace(':', '_')} besetzt")
    scale.clients[0].drop()
    await _until(lambda: hass.states.get(CONNECTED).attributes["error"])
    assert SCALE_ADDRESS[-5:].replace(":", "_") not in hass.states.get(CONNECTED).attributes["error"]
    await _until(lambda: scale.attempts > 3)
    scale.error = None
    await _until(_is(hass, CONNECTED, "on"))
    assert hass.states.get(CONNECTED).attributes["error"] is None


@pytest.mark.parametrize("lost", [True, False])
async def test_cache_is_cleared_only_if_it_may_be_stale(
    hass: HomeAssistant, scale: SimpleNamespace, lost: bool
) -> None:
    """Reißt der Funk beim Anmelden ab, ist der Cache in Ordnung."""
    await _until(_is(hass, CONNECTED, "on"))
    cleared = []

    async def fail(self: FakeScale, uuid: str, cb: Any) -> None:
        if lost:
            self.drop()
        raise BleakError("fehlgeschlagen")

    async def clear_cache(self: FakeScale) -> None:
        cleared.append(self)

    with patch.object(FakeScale, "start_notify", fail), patch.object(
        FakeScale, "clear_cache", clear_cache
    ):
        scale.clients[0].drop()
        await _until(lambda: scale.attempts > 3)
    assert bool(cleared) is not lost


async def test_silence(hass: HomeAssistant, scale: SimpleNamespace) -> None:
    """Die Trennung kam nie an: kein eingefrorener Wert, und neu verbinden, sobald sie sendet."""
    await _until(_is(hass, CONNECTED, "on"))
    with patch(f"{SCALE}.SCALE_SILENCE_S", 0.02):
        scale.on = False
        scale.clients[0].drop()
        await _until(_is(hass, CONNECTED, "off"))
        scale.on = True
        await _until(_is(hass, CONNECTED, "on"))
        scale.on = False
        scale.clients[-1].show(28.7)
        await _until(_is(hass, WEIGHT, "unknown"))
        attempts = scale.attempts
        assert hass.states.get(CONNECTED).state == "on"
        scale.on = True
        await _until(lambda: scale.attempts > attempts)
        assert scale.clients[-2].released


async def test_release_lets_go_of_both(hass: HomeAssistant, scale: SimpleNamespace) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    await hass.services.async_call("switch", "turn_on", {"entity_id": SWITCH}, blocking=True)
    await _until(_is(hass, CONNECTED, "off"))
    await asyncio.sleep(0.05)
    assert scale.attempts == 1
    assert scale.clients[0].released
    await hass.services.async_call("switch", "turn_off", {"entity_id": SWITCH}, blocking=True)
    await _until(_is(hass, CONNECTED, "on"))


async def test_release_while_connecting(hass: HomeAssistant, scale: SimpleNamespace) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    scale.wait = asyncio.Event()
    scale.clients[0].drop()
    await _until(lambda: scale.attempts == 2)
    await hass.services.async_call("switch", "turn_on", {"entity_id": SWITCH}, blocking=True)
    scale.wait.set()
    await asyncio.sleep(0.05)
    assert len(scale.clients) == 1  # der laufende Versuch wurde abgebrochen
    assert hass.states.get(CONNECTED).attributes["error"] is None
    await hass.services.async_call("switch", "turn_off", {"entity_id": SWITCH}, blocking=True)
    await _until(_is(hass, CONNECTED, "on"))


async def test_unload_releases_the_scale(hass: HomeAssistant, scale: SimpleNamespace) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    assert await hass.config_entries.async_reload(scale.entry.entry_id)
    assert scale.clients[0].released


async def test_not_every_message_is_written(hass: HomeAssistant, scale: SimpleNamespace) -> None:
    """Die Waage sendet zehnmal pro Sekunde, das wäre zu viel für die Datenbank."""
    await _until(_is(hass, CONNECTED, "on"))
    with patch(f"{SCALE}.SCALE_UPDATE_S", 0.05):
        scale.clients[0].show(1)
        scale.clients[0].show(2)
        assert hass.states.get(WEIGHT).state == "1.0"
        await asyncio.sleep(0.06)
        scale.clients[0].show(3)
        assert hass.states.get(WEIGHT).state == "3.0"


# ---------------------------------------------------------------------- Karte und Diagnose


async def test_card(hass: HomeAssistant, scale: SimpleNamespace, hass_ws_client: Any) -> None:
    from .test_websocket import Card

    await _until(_is(hass, CONNECTED, "on"))
    assert await async_setup_component(hass, "websocket_api", {})
    card = Card(hass, await hass_ws_client(hass))
    await card.call("subscribe", language="de")
    await card.sync()
    assert card.state["scale"] == {
        "type": "scale", "connected": True, "weight": None, "flow": None, "timer": None,
        "battery": None,
    }
    scale.clients[0].show(28.73, 1.42, 24.94, 85)
    await card.sync()
    assert card.state["scale"] == {
        "type": "scale", "connected": True, "weight": 28.7, "flow": 1.4, "timer": 24.9,
        "battery": 85,
    }
    scale.on = False
    scale.clients[0].drop()
    await _until(_is(hass, CONNECTED, "off"))
    await card.sync()
    assert card.state["scale"]["connected"] is False


async def test_card_forgets_the_scale_of_another_machine(
    hass: HomeAssistant, scale: SimpleNamespace, hass_ws_client: Any
) -> None:
    """Fällt die gezeigte Maschine weg, springt die Karte zur nächsten, hier einer ohne Waage."""
    from .test_websocket import Card

    other = MockConfigEntry(
        domain=DOMAIN, unique_id=OTHER_ADDRESS, data={CONF_ADDRESS: OTHER_ADDRESS}
    )
    other.add_to_hass(hass)
    assert await hass.config_entries.async_setup(other.entry_id)
    await _until(_is(hass, CONNECTED, "on"))
    assert await async_setup_component(hass, "websocket_api", {})
    card = Card(hass, await hass_ws_client(hass))
    await card.call("subscribe", language="de")
    scale.clients[0].show(28.73, 1.42, 24.94, 85)
    await card.sync()
    assert card.state["barista"]["entry_id"] == scale.entry.entry_id
    assert card.state["scale"]["weight"] == 28.7

    assert await hass.config_entries.async_unload(scale.entry.entry_id)
    await card.sync()
    assert card.state["barista"]["entry_id"] == other.entry_id
    assert card.state["scale"] == {
        "type": "scale", "connected": False, "weight": None, "flow": None, "timer": None,
        "battery": None,
    }
    assert await hass.config_entries.async_unload(other.entry_id)


async def test_diagnostics(hass: HomeAssistant, scale: SimpleNamespace) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    scale.clients[0].show(28.7)
    scale.clients[0].notify[WEIGHT_UUID](None, frame(kind=0x0F))
    data = await async_get_config_entry_diagnostics(hass, scale.entry)
    assert data["scale"]["connected"] is True
    assert data["scale"]["reading"]["weight"] == 28.7
    assert data["scale"]["raw_messages"][-1].startswith("030f")
    assert SCALE_ADDRESS not in json.dumps(data, default=str)


async def test_german_names(hass: HomeAssistant) -> None:
    hass.config.language = "de"
    entry, _clients, patches = await setup_integration(hass, {"scale": SCALE_ADDRESS})
    try:
        for entity_id in (
            "sensor.roxy_espresso_waage_gewicht", "sensor.roxy_espresso_waage_fluss",
            "sensor.roxy_espresso_waage_timer", "sensor.roxy_espresso_waage_akku",
            "binary_sensor.roxy_espresso_waage_verbunden",
        ):
            assert hass.states.get(entity_id) is not None, entity_id
        assert ADDRESS != SCALE_ADDRESS
        assert await hass.config_entries.async_unload(entry.entry_id)
    finally:
        for p in patches:
            p.stop()


async def test_invalid_messages_do_not_keep_an_old_weight_alive(
    hass: HomeAssistant, scale: SimpleNamespace
) -> None:
    """Eine tote Verbindung blockiert oft auch die nächste Bluetooth-Meldung."""
    await _until(_is(hass, CONNECTED, "on"))
    with patch(f"{SCALE}.SCALE_SILENCE_S", 0.04):
        scale.clients[0].drop()
        await _until(lambda: len(scale.clients) == 2 and scale.clients[-1].notify)
        client = scale.clients[-1]
        scale.on = False
        client.show(28)
        async with asyncio.timeout(1):
            while not client.released:
                client.show(kind=0x0F)
                await asyncio.sleep(0.005)
        assert _is(hass, WEIGHT, "unavailable")()
        assert hass.states.get(CONNECTED).attributes["error"]
        assert scale.attempts == 2
        scale.on = True
        await _until(_is(hass, CONNECTED, "on"))
        scale.clients[-1].show(4)
        client.show(29)  # Nachzügler der getrennten Waage
        assert _is(hass, WEIGHT, "4.0")()
        assert hass.states.get(CONNECTED).attributes["error"] is None


async def test_a_valid_reading_during_grace_avoids_reconnect(
    hass: HomeAssistant, scale: SimpleNamespace
) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    with patch(f"{SCALE}.SCALE_SILENCE_S", 0.05):
        scale.clients[0].drop()
        await _until(lambda: len(scale.clients) == 2 and scale.clients[-1].notify)
        scale.on = False
        client = scale.clients[-1]
        client.show(28)
        await _until(_is(hass, WEIGHT, "unknown"))
        client.show(31)
        assert _is(hass, WEIGHT, "31.0")()
        assert not client.released
        assert hass.states.get(CONNECTED).attributes["error"] is None


async def test_connect_timeout_keeps_a_signal_seen_during_backoff(
    hass: HomeAssistant, scale: SimpleNamespace
) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    scale.wait = asyncio.Event()
    with patch(f"{SCALE}.SUBSCRIBE_TIMEOUT_S", 0.02), patch(f"{SCALE}.RECONNECT_MIN_S", 0.05):
        scale.clients[0].drop()
        await _until(lambda: scale.attempts == 2)
        await _until(lambda: hass.states.get(CONNECTED).attributes["error"])
        scale.on = False
        scale.seen = time.monotonic()  # nur ein einziges neues Signal
        scale.wait.set()
        await _until(_is(hass, CONNECTED, "on"))
    assert scale.attempts == 3


async def test_release_cancels_stalled_subscription(
    hass: HomeAssistant, scale: SimpleNamespace
) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    subscribing = asyncio.Event()

    async def hang(*args: Any) -> None:
        subscribing.set()
        await asyncio.Event().wait()

    with patch.object(FakeScale, "start_notify", hang):
        scale.clients[0].drop()
        await _until(subscribing.is_set)
        scale.entry.runtime_data.async_pause()
        await _until(lambda: scale.clients[-1].released)
        assert _is(hass, CONNECTED, "off")()
    scale.entry.runtime_data.async_resume()
    await _until(_is(hass, CONNECTED, "on"))


async def test_stalled_cache_clear_does_not_block_recovery(
    hass: HomeAssistant, scale: SimpleNamespace
) -> None:
    await _until(_is(hass, CONNECTED, "on"))
    original = FakeScale.start_notify
    blocked = asyncio.Event()

    async def fail_once(self: FakeScale, uuid: str, cb: Callable) -> None:
        if not blocked.is_set():
            raise BleakError("stale")
        await original(self, uuid, cb)

    async def hang(self: FakeScale) -> None:
        blocked.set()
        await asyncio.Event().wait()

    with (
        patch("custom_components.roxy.ble.DISCONNECT_TIMEOUT_S", 0.03),
        patch.object(FakeScale, "start_notify", fail_once),
        patch.object(FakeScale, "clear_cache", hang),
    ):
        scale.clients[0].drop()
        await _until(blocked.is_set)
        await _until(_is(hass, CONNECTED, "on"))
        assert scale.clients[1].released
