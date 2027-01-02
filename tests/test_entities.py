"""Bedienung des Barista ohne Sprache: Empfehlung, Geschmack, Mahlgrad, Röstung, Bohnen."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.roxy.diagnostics import async_get_config_entry_diagnostics

from .common import REPLAY, advance, pump_run

ADVICE = "sensor.roxy_espresso_suggestion"
TASTE = "select.roxy_espresso_taste"
ROAST = "select.roxy_espresso_roast"
GRIND = "number.roxy_espresso_grind_setting"
NEW_BEANS = "button.roxy_espresso_new_beans"
BEANS = "select.roxy_espresso_beans"
BEANS_NAME = "text.roxy_espresso_name_of_the_beans"

COARSE = pump_run(4.2)
FITS = pump_run(7)


async def _brew(hass: HomeAssistant, roxy: SimpleNamespace, lines: list[str]) -> None:
    for line in lines:
        roxy.clients[-1].send(line)
    await advance(hass, 5)


async def _select(hass: HomeAssistant, entity_id: str, option: str) -> None:
    await hass.services.async_call(
        "select", "select_option", {"entity_id": entity_id, "option": option}, blocking=True
    )


async def _set_grind(hass: HomeAssistant, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": GRIND, "value": value}, blocking=True
    )


def _state(hass: HomeAssistant, entity_id: str) -> str:
    return hass.states.get(entity_id).state


async def test_before_the_first_shot(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    assert _state(hass, ADVICE) == STATE_UNKNOWN
    assert _state(hass, TASTE) == "unrated"
    assert _state(hass, ROAST) == "unspecified"
    assert _state(hass, GRIND) == STATE_UNKNOWN


async def test_choosing_a_taste_gives_a_suggestion(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    await _brew(hass, roxy, REPLAY)
    assert _state(hass, ADVICE) == "Grind is right"
    await _select(hass, TASTE, "sour")
    assert _state(hass, TASTE) == "sour"
    assert _state(hass, ADVICE) == "Brew ratio 1:1.7 → 1:1.9"
    text = hass.states.get(ADVICE).attributes["text"]
    assert text.startswith("The grind is right: 6.4 bar, 6 to 9 is good. My suggestion: ")


async def test_choice_can_be_withdrawn(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _brew(hass, roxy, REPLAY)
    await _select(hass, TASTE, "sour")
    await _select(hass, TASTE, "unrated")
    assert _state(hass, TASTE) == "unrated"
    assert _state(hass, ADVICE) == "Grind is right"


async def test_new_shot_resets_the_taste(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _brew(hass, roxy, FITS)
    await _select(hass, TASTE, "bitter")
    await _brew(hass, roxy, COARSE)
    assert _state(hass, TASTE) == "unrated"
    assert _state(hass, ADVICE) == "Grind one step finer"


async def test_grinder_setting(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _set_grind(hass, 12)
    assert _state(hass, GRIND) == "12.0"
    await _brew(hass, roxy, COARSE)
    assert _state(hass, ADVICE) == "Grind finer: 12 → 11"


async def test_roast(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _brew(hass, roxy, pump_run(5.5))
    assert _state(hass, ADVICE) == "Grind a bit coarse"
    await _select(hass, ROAST, "light")
    assert _state(hass, ROAST) == "light"
    assert _state(hass, ADVICE) == "Grind is right"
    await _select(hass, ROAST, "unspecified")
    assert _state(hass, ADVICE) == "Grind a bit coarse"


async def test_new_beans(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _brew(hass, roxy, FITS)
    await _select(hass, TASTE, "good")
    await _brew(hass, roxy, FITS)
    assert _state(hass, ADVICE) == "Like your last good shot"
    await hass.services.async_call("button", "press", {"entity_id": NEW_BEANS}, blocking=True)
    assert _state(hass, ADVICE) == "No shot with these beans yet"
    assert _state(hass, BEANS) == "Beans 2"


async def _name_beans(hass: HomeAssistant, name: str) -> None:
    await hass.services.async_call(
        "text", "set_value", {"entity_id": BEANS_NAME, "value": name}, blocking=True
    )


async def test_changing_beans(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    assert _state(hass, BEANS) == "Beans 1"
    await _name_beans(hass, "Brasil")
    assert _state(hass, BEANS_NAME) == _state(hass, BEANS) == "Brasil"
    await _set_grind(hass, 11)
    await _brew(hass, roxy, FITS)
    await _select(hass, TASTE, "good")
    await hass.services.async_call("button", "press", {"entity_id": NEW_BEANS}, blocking=True)
    await _name_beans(hass, "Kenia")
    await _set_grind(hass, 9)
    await _brew(hass, roxy, FITS)
    assert hass.states.get(BEANS).attributes["options"] == ["Brasil", "Kenia"]
    await _select(hass, BEANS, "Brasil")
    assert _state(hass, GRIND) == "11.0"
    assert _state(hass, ADVICE) == "Last good: grind 11 · 92 °C · 1:2"


async def test_beans_need_different_names(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _name_beans(hass, "Brasil")
    await _brew(hass, roxy, FITS)
    await hass.services.async_call("button", "press", {"entity_id": NEW_BEANS}, blocking=True)
    with pytest.raises(ServiceValidationError, match="Brasil"):
        await _name_beans(hass, "Brasil")
    assert _state(hass, BEANS) == "Beans 2"


async def test_options_change_the_suggestion(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _set_grind(hass, 12)
    await _brew(hass, roxy, COARSE)
    hass.config_entries.async_update_entry(
        roxy.entry, options={"finer_is_smaller": False, "grind_step": 0.5}
    )
    await hass.async_block_till_done()
    assert _state(hass, ADVICE) == "Grind finer: 12 → 12.5"


async def test_changing_the_basket_keeps_earlier_doses(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    await _brew(hass, roxy, FITS)
    for dose in (12, 9):
        hass.config_entries.async_update_entry(roxy.entry, options={"dose_g": dose})
        await hass.async_block_till_done()
    assert [shot.dose_g for shot in roxy.entry.runtime_data.barista.shots] == [12]


async def test_works_without_the_machine(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Getrunken wird oft erst, wenn die Maschine schon wieder aus ist."""
    await _brew(hass, roxy, FITS)
    roxy.entry.runtime_data.async_pause()
    await hass.async_block_till_done()
    for entity_id in (ADVICE, TASTE, ROAST, GRIND, NEW_BEANS, BEANS, BEANS_NAME):
        assert _state(hass, entity_id) != STATE_UNAVAILABLE
    await _select(hass, TASTE, "sour")
    assert _state(hass, ADVICE) == "Brew ratio 1:2 → 1:2.2"


async def test_survives_reload(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _set_grind(hass, 12)
    await _select(hass, ROAST, "dark")
    await _brew(hass, roxy, COARSE)
    await _select(hass, TASTE, "sour")
    ids = (ADVICE, TASTE, ROAST, GRIND, BEANS, BEANS_NAME)
    before = [(s.state, s.attributes) for s in map(hass.states.get, ids)]
    assert await hass.config_entries.async_reload(roxy.entry.entry_id)
    await hass.async_block_till_done()
    assert [(s.state, s.attributes) for s in map(hass.states.get, ids)] == before
    assert before[0][0] == "Grind finer: 12 → 11"


async def test_suggestion_is_ready_when_the_shot_event_fires(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    """Für eine Benachrichtigung, die nach jedem Bezug die Empfehlung mitschickt."""
    seen: list[tuple[str, str]] = []

    @callback
    def on_change(event: Event) -> None:
        if event.data["entity_id"] == "event.roxy_espresso_shot":
            seen.append((_state(hass, ADVICE), _state(hass, TASTE)))

    hass.bus.async_listen("state_changed", on_change)
    await _brew(hass, roxy, FITS)
    await _select(hass, TASTE, "good")
    await _brew(hass, roxy, COARSE)
    assert seen == [("Grind is right", "unrated"), ("Grind one step finer", "unrated")]


async def test_suggestion_in_german(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    hass.config.language = "de"
    await _brew(hass, roxy, FITS)
    assert _state(hass, ADVICE) == "Mahlgrad passt"
    assert hass.states.get(ADVICE).attributes["text"].startswith("Der Mahlgrad passt: 7 bar")


async def test_removing_the_machine_removes_its_data(
    hass: HomeAssistant, hass_storage: dict[str, Any], roxy: SimpleNamespace
) -> None:
    await _brew(hass, roxy, FITS)
    assert await hass.config_entries.async_unload(roxy.entry.entry_id)
    key = f"roxy.{roxy.entry.entry_id}"
    assert hass_storage[key]["data"]["shots"]
    await hass.config_entries.async_remove(roxy.entry.entry_id)
    assert key not in hass_storage


async def test_diagnostics_contain_the_barista(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _brew(hass, roxy, FITS)
    await _select(hass, TASTE, "sour")
    diagnostics = await async_get_config_entry_diagnostics(hass, roxy.entry)
    (shot,) = diagnostics["barista"]["shots"]
    assert shot["taste"] == "sour"
    assert "curve" not in shot  # die Rohdaten stehen schon in raw_shots
    json.dumps(diagnostics)


# ---------------------------------------------------------------------- Übersetzungen

INTEGRATION = Path(__file__).parents[1] / "custom_components" / "roxy"


def _texts(name: str) -> dict[str, Any]:
    return json.loads((INTEGRATION / name).read_text())


def _keys(tree: Any, path: str = "") -> set[str]:
    if not isinstance(tree, dict):
        return {path}
    return {key for name, branch in tree.items() for key in _keys(branch, f"{path}/{name}")}


def test_translations_are_complete() -> None:
    strings = _texts("strings.json")
    assert _texts("translations/en.json") == strings
    assert _keys(_texts("translations/de.json")) == _keys(strings)


@pytest.mark.parametrize("name", ["strings.json", "translations/de.json"])
async def test_every_entity_is_translated(
    hass: HomeAssistant, roxy: SimpleNamespace, name: str
) -> None:
    texts = _texts(name)["entity"]
    entities = er.async_entries_for_config_entry(er.async_get(hass), roxy.entry.entry_id)
    assert len(entities) > 20
    for entity in entities:
        translation = texts[entity.domain][entity.translation_key]
        assert translation["name"]
        options = (entity.capabilities or {}).get("options")
        if options and entity.translation_key not in ("beans", "profile", "grinder"):  # Namen vergibt der Besitzer
            assert set(translation["state"]) == set(options), entity.entity_id


async def test_choosing_the_grinder(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    grinder = "select.roxy_espresso_grinder"
    assert _state(hass, grinder) == "Grinder 1"
    await _set_grind(hass, 12)
    barista = roxy.entry.runtime_data.barista
    barista.async_new_grinder("Niche")
    await hass.async_block_till_done()
    assert _state(hass, grinder) == "Niche"
    assert hass.states.get(grinder).attributes["options"] == ["Grinder 1", "Niche"]
    assert _state(hass, GRIND) == STATE_UNKNOWN
    await _select(hass, grinder, "Grinder 1")
    assert float(_state(hass, GRIND)) == 12


async def test_diagnostics_leave_out_notes(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _brew(hass, roxy, FITS)
    roxy.entry.runtime_data.barista.async_update_shot(1, saved=True, note="für Oma")
    data = await async_get_config_entry_diagnostics(hass, roxy.entry)
    assert "Oma" not in json.dumps(data, default=str)
    assert roxy.entry.runtime_data.barista.shots[0].note == "für Oma"


async def test_profile_options_follow_the_selected_beans(
    hass: HomeAssistant, roxy: SimpleNamespace
) -> None:
    profile = "select.roxy_espresso_brew_profile"
    barista = roxy.entry.runtime_data.barista
    barista.async_set_grind(12)
    barista.async_set_profile(1, "Crème", 15)
    assert hass.states.get(profile).attributes["options"] == ["Default", "Crème"]
    assert _state(hass, profile) == "Crème"
    assert _state(hass, GRIND) == STATE_UNKNOWN
    await _select(hass, profile, "Default")
    assert float(_state(hass, GRIND)) == 12
    barista.async_new_beans("Kenia")
    assert hass.states.get(profile).attributes["options"] == ["Default"]
