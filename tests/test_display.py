"""Entität für kleine Wanddisplays: alles für eine Kachel, klein genug für eine Nachricht."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.service import async_get_all_descriptions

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


async def _rate(hass: HomeAssistant, shot_id: int, taste: str) -> None:
    await hass.services.async_call(
        "roxy",
        "rate_shot",
        {"entity_id": TASTE, "shot_id": shot_id, "taste": taste},
        blocking=True,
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
    assert state.attributes["shot_id"] is state.attributes["shot_taste"] is None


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
    assert live["shot_id"] is live["shot_taste"] is None


async def test_result_after_a_shot(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _brew(hass, roxy, REPLAY)
    await _rate(hass, _attributes(hass)["shot_id"], "sour")
    shown = _attributes(hass)
    assert shown["shot_taste"] == hass.states.get(TASTE).state == "sour"
    assert shown["headline"] == ["Brew ratio 1:1.7 to 1:1.9"]
    assert " ".join(shown["advice"]).startswith("The grind is right: 6.4 bar, 6 to 9 is good.")
    assert len(shown["pressures"]) == shown["points"] == CURVE_POINTS
    assert shown["good_pressures"] == []
    assert (shown["may_rate"], shown["beans"]) == (True, "Beans 1")


async def test_delayed_rating_follows_the_displayed_shot(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Das Display zeigt noch den ersten Bezug, wenn der zweite schon fertig ist."""
    await _brew(hass, roxy, pump_run(7))
    shown = _attributes(hass)
    assert shown["shot_taste"] == "unrated"
    await _brew(hass, roxy, pump_run(8))
    assert _attributes(hass)["shot_id"] != shown["shot_id"]
    await _rate(hass, shown["shot_id"], "sour")
    first, second = roxy.entry.runtime_data.barista.shots
    assert (first.taste, second.taste) == ("sour", None)
    assert _attributes(hass)["shot_taste"] == hass.states.get(TASTE).state == "unrated"

    await _select(hass, TASTE, "good")
    await _rate(hass, shown["shot_id"], "unrated")
    first, second = roxy.entry.runtime_data.barista.shots
    assert (first.taste, second.taste) == (None, "good")


async def test_deleted_shot_never_rates_the_latest(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    await _brew(hass, roxy, pump_run(7))
    shot_id = _attributes(hass)["shot_id"]
    await _brew(hass, roxy, pump_run(8))
    barista = roxy.entry.runtime_data.barista
    barista.async_delete_shot(shot_id)
    with pytest.raises(ServiceValidationError):
        await _rate(hass, shot_id, "sour")
    assert barista.last_shot.taste is None


@pytest.mark.parametrize(
    "fields",
    [{}, {"shot_id": None}, {"shot_id": True}, {"shot_id": 1.5}, {"shot_id": 1, "taste": "bad"}],
)
async def test_rating_rejects_missing_or_invalid_fields(
    hass: HomeAssistant, roxy: SimpleNamespace, fields: dict
) -> None:
    await _brew(hass, roxy, REPLAY)
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            "roxy", "rate_shot", {"entity_id": TASTE, "taste": "sour", **fields}, blocking=True
        )
    assert roxy.entry.runtime_data.barista.last_shot.taste is None


async def test_rating_requires_the_taste_entity(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    await _brew(hass, roxy, REPLAY)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "roxy",
            "rate_shot",
            {"entity_id": "select.roxy_espresso_roast", "shot_id": 1, "taste": "sour"},
            blocking=True,
        )
    assert roxy.entry.runtime_data.barista.last_shot.taste is None


async def test_rating_action_offers_the_same_tastes_as_the_select(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    fields = (await async_get_all_descriptions(hass))["roxy"]["rate_shot"]["fields"]
    assert fields["shot_id"]["required"] and fields["taste"]["required"]
    options = fields["taste"]["selector"]["select"]["options"]
    assert options == hass.states.get(TASTE).attributes["options"]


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
    assert shown["shot_id"] is shown["shot_taste"] is None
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
