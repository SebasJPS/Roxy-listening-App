"""Raumklima: Sensoren finden, mit dem Bezug speichern, in den Rat einbeziehen."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

from custom_components.roxy.advice import Brew, Room, Taste, advise, check, room_shift
from custom_components.roxy.barista import Barista
from custom_components.roxy.phrases import tell, unrated

from .common import ADDRESS, MockConfigEntry, advance, pump_run
from .test_advice import Rating, brew as shot

TEMP = "sensor.kueche_temperatur"
HUMIDITY = "sensor.kueche_feuchte"
FITS = pump_run(7)

NORMAL = Room(21, 45)


def _with(brew: Brew, room: Room) -> Brew:
    return Brew(brew.metrics, brew.setup, brew.grind, room=room)


# ---------------------------------------------------------------------- Regeln


@pytest.mark.parametrize(
    ("now", "humidity", "temp"),
    [
        (Room(21, 56), 0, 0),
        (Room(21, 57), 1, 0),
        (Room(21, 33), -1, 0),
        (Room(25, 45), 0, 1),
        (Room(17, 45), 0, -1),
        (Room(None, 70), 1, 0),
        (Room(), 0, 0),
    ],
)
def test_noticeable_change(now: Room, humidity: int, temp: int) -> None:
    assert room_shift(now, NORMAL) == (humidity, temp)


def _drifted(pressure: float, room: Room, taste: Taste | None = None) -> str:
    good = _with(shot(7, grind=11), NORMAL)
    now = _with(shot(pressure, grind=11), room)
    history = [Rating(Taste.GOOD, good, None)]
    if taste is None:
        return unrated(check(now, history), now, "de")
    return tell(advise(taste, now, history=history), now, taste, "de")


def test_humid_air_explains_a_slower_shot() -> None:
    text = _drifted(8.2, Room(21, 68))
    assert "Ein Grund kann die feuchtere Luft sein: 68 statt 45 Prozent." in text
    assert "feuchtere Luft" in _drifted(8.2, Room(21, 68), Taste.BITTER)


def test_dry_air_explains_a_faster_shot() -> None:
    text = _drifted(5.9, Room(21, 30))
    assert "Meist altern dann die Bohnen." in text
    assert "Ein Grund kann auch die trockenere Luft sein: 30 statt 45 Prozent." in text


def test_humidity_is_not_blamed_for_the_opposite() -> None:
    assert "Luft" not in _drifted(5.9, Room(21, 68))
    assert "Luft" not in _drifted(8.2, Room(21, 47))


def test_room_temperature_is_mentioned() -> None:
    text = _drifted(8.2, Room(28, 46))
    assert "Im Raum war es wärmer, 28 statt 21 Grad, auch das kann mitspielen." in text
    assert "Im Raum war es kälter, 15 statt 21 Grad" in _drifted(5.9, Room(15, 46))


def test_cold_room_explains_cold_water() -> None:
    now = _with(shot(7, temp=92, brew_temp=89), Room(14, 45))
    text = tell(advise(Taste.SOUR, now), now, Taste.SOUR, "de")
    assert "Im Raum waren es nur 14 Grad, lass die Maschine länger aufheizen." in text
    warm = _with(shot(7, temp=92, brew_temp=89), NORMAL)
    assert "Raum" not in tell(advise(Taste.SOUR, warm), warm, Taste.SOUR, "de")


# ---------------------------------------------------------------------- Sensoren


def _measure(hass: HomeAssistant, temp: Any, humidity: Any, unit: str = "°C") -> None:
    hass.states.async_set(TEMP, temp, {"device_class": "temperature", "unit_of_measurement": unit})
    hass.states.async_set(
        HUMIDITY, humidity, {"device_class": "humidity", "unit_of_measurement": "%"}
    )


def _barista(roxy: SimpleNamespace) -> Barista:
    return roxy.entry.runtime_data.barista


async def _choose(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    hass.config_entries.async_update_entry(
        roxy.entry, options={"room_temperature": TEMP, "room_humidity": HUMIDITY}
    )
    await hass.async_block_till_done()


def _kitchen(hass: HomeAssistant, roxy: SimpleNamespace) -> ar.AreaEntry:
    """Die Roxy steht in der Küche."""
    area = ar.async_get(hass).async_create("Küche")
    devices = dr.async_get(hass)
    (machine,) = dr.async_entries_for_config_entry(devices, roxy.entry.entry_id)
    devices.async_update_device(machine.id, area_id=area.id)
    return area


def _device(hass: HomeAssistant, area: ar.AreaEntry, name: str, *kinds: str) -> list[str]:
    """Gerät mit Sensoren in einem Bereich."""
    entry = MockConfigEntry(domain="test", title=name)
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("test", name)}, name=name
    )
    dr.async_get(hass).async_update_device(device.id, area_id=area.id)
    return [
        er.async_get(hass).async_get_or_create(
            "sensor", "test", f"{name}_{kind}", config_entry=entry, device_id=device.id,
            original_device_class=kind, suggested_object_id=f"{name}_{kind}",
        ).entity_id
        for kind in kinds
    ]


async def test_no_sensors(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    assert _barista(roxy).room.now == Room()


async def test_chosen_sensors(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    _measure(hass, "21.46", "48.2")
    await _choose(hass, roxy)
    assert _barista(roxy).room.now == Room(21.5, 48)
    _measure(hass, "70", "48", unit="°F")
    assert _barista(roxy).room.now == Room(21.1, 48)


@pytest.mark.parametrize("bad", ["unavailable", "unknown", "nan", "", "kalt"])
async def test_sensor_without_a_value(hass: HomeAssistant, roxy: SimpleNamespace, bad: str) -> None:
    _measure(hass, bad, bad)
    await _choose(hass, roxy)
    assert _barista(roxy).room.now == Room()


async def test_sensors_of_the_area(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Hat der Bereich in Home Assistant eigene Sensoren, muss man nichts auswählen."""
    _measure(hass, "22", "51")
    area = _kitchen(hass, roxy)
    ar.async_get(hass).async_update(
        area.id, temperature_entity_id=TEMP, humidity_entity_id=HUMIDITY
    )
    assert _barista(roxy).room.now == Room(22, 51)


async def test_room_sensor_in_the_area(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Ein Gerät mit Temperatur und Feuchte ist ein Raumsensor, ein Kühlschrank nicht."""
    area = _kitchen(hass, roxy)
    (fridge,) = _device(hass, area, "fridge", "temperature")
    hass.states.async_set(fridge, "5", {"unit_of_measurement": "°C"})
    assert _barista(roxy).room.now == Room()
    temp, humidity = _device(hass, area, "climate", "temperature", "humidity")
    hass.states.async_set(temp, "23", {"unit_of_measurement": "°C"})
    hass.states.async_set(humidity, "55", {"unit_of_measurement": "%"})
    assert _barista(roxy).room.now == Room(23, 55)
    # Zwei davon: Welcher gilt, muss man sagen.
    _device(hass, area, "second", "temperature", "humidity")
    assert _barista(roxy).room.now == Room()


async def test_shot_remembers_the_room(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    _measure(hass, "21", "45")
    await _choose(hass, roxy)
    await _brew(hass, roxy)
    _measure(hass, "28", "70")
    assert _barista(roxy).shots[0].room == Room(21, 45)
    assert _barista(roxy).as_dict()["shots"][0]["room"] == {"temp_c": 21, "humidity": 45}


async def _brew(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    for line in FITS:
        roxy.clients[-1].send(line)
    await advance(hass, 5)


async def test_warns_before_the_next_shot(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    _measure(hass, "21", "45")
    await _choose(hass, roxy)
    barista = _barista(roxy)
    await _brew(hass, roxy)
    before = barista.text("de")
    changes = []
    barista.async_add_listener(lambda: changes.append(barista.text("de")))
    _measure(hass, "21", "50")
    await hass.async_block_till_done()
    assert (barista.text("de"), changes) == (before, [])
    _measure(hass, "21", "66")
    await hass.async_block_till_done()
    assert changes == [
        f"{before} Die Luft ist jetzt feuchter als bei diesem Bezug, 66 statt 45 Prozent. "
        "Läuft der nächste langsamer, mahle etwas gröber."
    ]
    _measure(hass, "15", "30")
    await hass.async_block_till_done()
    assert barista.text("de") == (
        f"{before} Die Luft ist jetzt trockener als bei diesem Bezug, 30 statt 45 Prozent. "
        "Läuft der nächste schneller, mahle etwas feiner. "
        "Im Raum ist es kälter, 15 statt 21 Grad. Wärme Siebträger und Tasse gut vor."
    )
    assert barista.text_on(barista.shots[0], "de") == before
    # Der nächste Bezug läuft schon unter den neuen Bedingungen, damit ist alles gesagt.
    await _brew(hass, roxy)
    assert "Luft ist jetzt" not in barista.text("de")


async def test_options(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    hass.config_entries.async_update_entry(roxy.entry, options={"dose_g": 17})
    flow = hass.config_entries.options
    result = await flow.async_init(roxy.entry.entry_id)
    result = await flow.async_configure(result["flow_id"], {"next_step_id": "room"})
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "room")
    result = await flow.async_configure(result["flow_id"], {"room_temperature": TEMP})
    assert roxy.entry.options == {"dose_g": 17, "room_temperature": TEMP}
    result = await flow.async_init(roxy.entry.entry_id)
    result = await flow.async_configure(result["flow_id"], {"next_step_id": "room"})
    await flow.async_configure(result["flow_id"], {})
    assert roxy.entry.options == {"dose_g": 17}
    assert ADDRESS  # unverändert eingerichtet
