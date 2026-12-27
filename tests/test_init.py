"""Integrationstest: Einrichtung, Live-Daten, Bezugsende, App-Pause, Config-Flow."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from bleak.backends.scanner import AdvertisementData
from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.config_entries import SOURCE_BLUETOOTH, SOURCE_USER
from homeassistant.const import CONF_ADDRESS, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util

from custom_components.roxy.const import DOMAIN, SERVICE_UUID

from .common import (
    ADDRESS,
    DEVICE,
    REPLAY,
    MockConfigEntry,
    async_fire_time_changed,
    setup_integration,
)


def service_info(name: str = "ROXY") -> BluetoothServiceInfoBleak:
    adv = AdvertisementData(
        local_name="ROXY", manufacturer_data={}, service_data={},
        service_uuids=[SERVICE_UUID], tx_power=None, rssi=-60, platform_data=(),
    )
    return BluetoothServiceInfoBleak(
        name=name, address=ADDRESS, rssi=-60, manufacturer_data={}, service_data={},
        service_uuids=[SERVICE_UUID], source="local", device=DEVICE, advertisement=adv,
        connectable=True, time=0, tx_power=None,
    )


async def test_shot_flow(hass: HomeAssistant) -> None:
    entry, clients, patches = await setup_integration(hass, {"pause_minutes": 5})
    try:
        assert len(clients) == 1
        c = clients[0]
        assert hass.states.get("binary_sensor.roxy_espresso_connected").state == STATE_ON
        # vor dem ersten TEMP: Temperaturen nicht verfügbar
        assert hass.states.get("sensor.roxy_espresso_brew_temperature").state == STATE_UNAVAILABLE

        events = []
        hass.bus.async_listen("state_changed", lambda e: events.append(e)
                              if e.data["entity_id"] == "event.roxy_espresso_shot" else None)

        brewing_seen = False
        for line in REPLAY:
            c.send(line)
            await hass.async_block_till_done()
            if hass.states.get("binary_sensor.roxy_espresso_brewing").state == STATE_ON:
                brewing_seen = True
                assert float(hass.states.get("sensor.roxy_espresso_pressure").state) >= 0
        assert brewing_seen
        assert hass.states.get("binary_sensor.roxy_espresso_brewing").state == STATE_OFF
        assert hass.states.get("binary_sensor.roxy_espresso_ready").state in (STATE_ON, STATE_OFF)
        assert float(hass.states.get("sensor.roxy_espresso_heater_temperature").state) > 80

        # Ergebnis erst nach der Nachlaufzeit
        assert hass.states.get("sensor.roxy_espresso_shots").state == "0"
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
        await hass.async_block_till_done()
        assert hass.states.get("sensor.roxy_espresso_shots").state == "1"
        assert hass.states.get("sensor.roxy_espresso_last_shot_duration").state == "24.9"
        assert hass.states.get("sensor.roxy_espresso_last_shot_weight").state == "28.7"
        last = hass.states.get("sensor.roxy_espresso_last_shot")
        assert last.attributes["weight_g"] == 28.7
        assert len(last.attributes["curve"]["pressure"]) > 40
        ev = hass.states.get("event.roxy_espresso_shot")
        assert ev.attributes["event_type"] == "shot_finished"
        assert ev.attributes["duration_s"] == 24.9
        assert len(events) == 1

        # App-Pause: trennt, verbindet nach dem Ausschalten wieder
        await hass.services.async_call("switch", "turn_on",
            {"entity_id": "switch.roxy_espresso_release_for_roxy_app"}, blocking=True)
        await hass.async_block_till_done()
        assert hass.states.get("switch.roxy_espresso_release_for_roxy_app").state == STATE_ON
        assert hass.states.get("binary_sensor.roxy_espresso_connected").state == STATE_OFF
        assert hass.states.get("sensor.roxy_espresso_pressure").state == STATE_UNAVAILABLE
        assert not c.is_connected
        # Ergebnis des letzten Bezugs bleibt
        assert hass.states.get("sensor.roxy_espresso_last_shot_weight").state == "28.7"

        await hass.services.async_call("switch", "turn_off",
            {"entity_id": "switch.roxy_espresso_release_for_roxy_app"}, blocking=True)
        await hass.async_block_till_done()
        assert len(clients) == 2
        assert hass.states.get("binary_sensor.roxy_espresso_connected").state == STATE_ON

        # Pause läuft von selbst ab
        await hass.services.async_call("switch", "turn_on",
            {"entity_id": "switch.roxy_espresso_release_for_roxy_app"}, blocking=True)
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=6))
        await hass.async_block_till_done()
        assert hass.states.get("switch.roxy_espresso_release_for_roxy_app").state == STATE_OFF
        assert len(clients) == 3

        # Verbindungsabbruch durch die Maschine (ausgeschaltet)
        await clients[-1].disconnect()
        await hass.async_block_till_done()
        assert hass.states.get("binary_sensor.roxy_espresso_connected").state == STATE_OFF

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    finally:
        for p in patches:
            p.stop()


async def test_short_flush_not_counted(hass: HomeAssistant) -> None:
    entry, clients, patches = await setup_integration(hass)
    try:
        c = clients[0]
        c.send("SHOT:10;6;1.6;1.6;92;91;90;92;30.5;0.0;1000;0;1;0;1")
        c.send("SHOT:0;0;0;0;92;91;90;92;30.5;0.0;2000;0;0;3;0")
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
        await hass.async_block_till_done()
        assert hass.states.get("sensor.roxy_espresso_shots").state == "0"
        assert await hass.config_entries.async_unload(entry.entry_id)
    finally:
        for p in patches:
            p.stop()


async def test_config_flow_bluetooth(hass: HomeAssistant) -> None:
    with patch("custom_components.roxy.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=service_info()
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "bluetooth_confirm"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["data"] == {CONF_ADDRESS: ADDRESS}

        # zweites Mal: schon eingerichtet
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=service_info()
        )
        assert result["type"] is FlowResultType.ABORT


async def test_config_flow_user(hass: HomeAssistant) -> None:
    with patch("custom_components.roxy.config_flow.async_discovered_service_info", return_value=[]):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        assert result["type"] is FlowResultType.ABORT and result["reason"] == "no_devices_found"
    with (
        patch("custom_components.roxy.config_flow.async_discovered_service_info", return_value=[service_info()]),
        patch("custom_components.roxy.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        assert result["step_id"] == "user"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_ADDRESS: ADDRESS})
        assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_config_flow_user_names_the_machine(hass: HomeAssistant) -> None:
    """Fehlt der Name in der Werbung, setzt HA dafür die Adresse ein."""
    nameless = service_info(name=ADDRESS)
    with patch("custom_components.roxy.config_flow.async_discovered_service_info", return_value=[nameless]):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    (selector,) = result["data_schema"].schema.values()
    assert selector.container == {ADDRESS: f"Roxy Espresso ({ADDRESS})"}


async def test_config_flow_user_scans_actively(hass: HomeAssistant) -> None:
    """Passive Scanner sehen Name und Service-UUID womöglich nicht: vor dem Aufgeben aktiv suchen."""
    found = []

    async def scan(_hass: HomeAssistant) -> None:
        found.append(service_info())

    with (
        patch("custom_components.roxy.config_flow.async_discovered_service_info",
              side_effect=lambda *args, **kwargs: list(found)),
        # Ältere HA-Versionen kennen die Funktion nicht.
        patch("homeassistant.components.bluetooth.async_request_active_scan", scan, create=True),
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["step_id"] == "user"


async def test_options_flow(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={CONF_ADDRESS: ADDRESS})
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={"scale": "11:22:33:44:55:66"})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["settings", "scale", "room"]
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    assert result["step_id"] == "settings"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "pause_minutes": 10, "min_shot_seconds": 8, "ready_delta": 2,
            "dose_g": 20, "finer_is_smaller": False,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {
        "pause_minutes": 10, "min_shot_seconds": 8, "ready_delta": 2,
        "dose_g": 20, "finer_is_smaller": False, "grind_step": 1,
        "scale": "11:22:33:44:55:66",  # bleibt gewählt
    }
