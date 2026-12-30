"""Entität für kleine Wanddisplays: alles für eine Kachel, klein genug für eine Nachricht."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant

from custom_components.roxy.display import CHUNK_BYTES, CURVE_POINTS, chunks, resampled

from .common import REPLAY, advance, async_capture_events, pump_run

DISPLAY = "binary_sensor.roxy_espresso_display"
TASTE = "select.roxy_espresso_taste"
BUDGET = 2000  # Tessera nimmt 2600 Byte, Geschmack und Schalter brauchen auch Platz


def _attributes(hass: HomeAssistant) -> dict:
    return hass.states.get(DISPLAY).attributes


async def _brew(hass: HomeAssistant, roxy: SimpleNamespace, lines: list[str]) -> None:
    for line in lines:
        roxy.clients[-1].send(line)
    await advance(hass, 5)


async def _select(hass: HomeAssistant, entity_id: str, option: str) -> None:
    await hass.services.async_call(
        "select", "select_option", {"entity_id": entity_id, "option": option}, blocking=True
    )


@pytest.fixture(autouse=True)
def every_packet():
    """Die Tests schicken einen ganzen Bezug in einem Augenblick."""
    with patch("custom_components.roxy.display.LIVE_UPDATE_S", 0):
        yield


async def test_before_the_first_shot(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    state = hass.states.get(DISPLAY)
    assert state.state == "off"
    assert state.attributes["phase"] == "on"  # verbunden, aber noch keine Temperatur
    assert (state.attributes["pressures"], state.attributes["shot_at"]) == ([], None)
    assert state.attributes["may_rate"] is False


async def test_phases(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    client = roxy.clients[-1]
    client.send("TEMP:93;40;40;40;0")
    assert _attributes(hass)["phase"] == "heating"
    assert (_attributes(hass)["heater"], _attributes(hass)["target"]) == (40, 93)
    client.send("TEMP:93;93;93;93;0")
    assert _attributes(hass)["phase"] == "ready"
    client.send(pump_run(7)[0])
    assert (hass.states.get(DISPLAY).state, _attributes(hass)["phase"]) == ("on", "brewing")
    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": "switch.roxy_espresso_release_for_roxy_app"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert (hass.states.get(DISPLAY).state, _attributes(hass)["phase"]) == ("off", "paused")


async def test_switched_off(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Der letzte Bezug bleibt stehen, wenn die Maschine aus ist."""
    await _brew(hass, roxy, REPLAY)
    with patch(
        "custom_components.roxy.coordinator.bluetooth.async_ble_device_from_address",
        return_value=None,
    ):
        roxy.clients[-1].drop()
        await hass.async_block_till_done()
        assert _attributes(hass)["phase"] == "off"
        assert _attributes(hass)["heater"] is None
        assert _attributes(hass)["weight"] == 28.7


async def test_live_values_and_the_good_shot_behind_them(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    await _brew(hass, roxy, pump_run(7))
    await _select(hass, TASTE, "good")
    for line in pump_run(8)[:11]:
        roxy.clients[-1].send(line)
    live = _attributes(hass)
    assert (live["pressure"], live["seconds"], live["weight"]) == (8, 10, 14)
    assert live["target_weight"] == 36
    assert set(live["pressures"]) == {8}
    assert set(live["good_pressures"]) == {7}
    assert len(live["pressures"]) < len(live["good_pressures"]) <= live["points"] == CURVE_POINTS
    assert live["may_rate"] is False


async def test_result_after_a_shot(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _brew(hass, roxy, REPLAY)
    await _select(hass, TASTE, "sour")
    shown = _attributes(hass)
    assert shown["headline"] == ["Brew ratio 1:1.7 to 1:1.9"]
    assert " ".join(shown["advice"]).startswith("The grind is right: 6.4 bar, 6 to 9 is good.")
    assert len(shown["pressures"]) == shown["points"] == CURVE_POINTS
    assert shown["good_pressures"] == []
    assert (shown["may_rate"], shown["beans"]) == (True, "Beans 1")


async def test_the_reference_is_never_the_shot_itself(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    await _brew(hass, roxy, pump_run(7))
    await _select(hass, TASTE, "good")
    assert _attributes(hass)["good_pressures"] == []


async def test_other_beans(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Gezeigt wird nur, was zu den Bohnen in der Mühle gehört, und nur das ist zu bewerten."""
    await _brew(hass, roxy, REPLAY)
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.roxy_espresso_new_beans"}, blocking=True
    )
    shown = _attributes(hass)
    assert (shown["beans"], shown["may_rate"]) == ("Beans 2", False)
    assert (shown["pressures"], shown["weight"]) == ([], None)


async def test_fits_into_one_message(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    hass.config.language = "de"
    await _brew(hass, roxy, pump_run(11.5))
    await _select(hass, TASTE, "good")
    await _brew(hass, roxy, pump_run(12.5, 20, seconds=150))
    await _select(hass, TASTE, "sour_and_bitter")
    size = len(json.dumps(dict(_attributes(hass)), ensure_ascii=False).encode())
    assert size < BUDGET


async def test_written_at_most_once_a_second(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    changes = async_capture_events(hass, "state_changed")
    with patch("custom_components.roxy.display.LIVE_UPDATE_S", 60):
        for line in pump_run(7):
            roxy.clients[-1].send(line)
        await hass.async_block_till_done()
    written = [e.data["new_state"].state for e in changes if e.data["entity_id"] == DISPLAY]
    assert written == ["on", "off"]  # Anfang und Ende kommen immer sofort


def test_resampled() -> None:
    assert resampled([0, 2, 4], [0, 4, 8], step=1) == [0, 2, 4, 6, 8]
    assert resampled([3, 4], [5, 6], step=1) == [5, 5, 5, 5, 6]
    assert resampled([], [], step=1) == []


def test_chunks() -> None:
    text = "Größer mahlen: für süßere Tassen, " * 6
    parts = chunks(text)
    assert " ".join(parts) == " ".join(text.split())
    assert all(len(part.encode()) <= CHUNK_BYTES for part in parts)
    assert chunks(None) == []
    assert "".join(chunks("ü" * 60)) == "ü" * 60
