"""Schnittstelle der Barista-Karte: Zustand abonnieren, bewerten, Bohnen verwalten."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.roxy.barista import Barista

from .common import REPLAY, advance, pump_run

COARSE = pump_run(4.2)
FITS = pump_run(7)
RELEASE = "switch.roxy_espresso_release_for_roxy_app"


class Card:
    """So spricht die Karte mit Home Assistant."""

    def __init__(self, hass: HomeAssistant, client: Any) -> None:
        self._hass = hass
        self._client = client
        self.state: dict[str, Any] = {}  # letzte Nachricht je Art
        self.live: list[dict[str, Any]] = []

    async def call(self, command: str, **data: Any) -> Any:
        """Befehl schicken und auf die Antwort warten; Ereignisse davor mitnehmen."""
        await self._client.send_json_auto_id({"type": f"roxy/{command}", **data})
        while (message := await self._client.receive_json())["type"] == "event":
            self._take(message["event"])
        return message

    async def change(self, command: str, **data: Any) -> dict[str, Any]:
        """Befehl, der gelingen muss. Zurück kommt der Stand danach."""
        message = await self.call(command, entry_id=self.state["barista"]["entry_id"], **data)
        assert message["success"], message
        await self.sync()
        return self.state["barista"]

    async def sync(self) -> None:
        """Alles einlesen, was schon unterwegs ist."""
        await self._hass.async_block_till_done()
        await self._client.send_json_auto_id({"type": "ping"})
        while (message := await self._client.receive_json())["type"] != "pong":
            self._take(message["event"])

    def _take(self, event: dict[str, Any]) -> None:
        self.state[event["type"]] = event
        if event["type"] == "live":
            self.live.append(event)


@pytest.fixture
async def card(hass: HomeAssistant, roxy: SimpleNamespace, hass_ws_client: Any) -> Card:
    assert await async_setup_component(hass, "websocket_api", {})
    card = Card(hass, await hass_ws_client(hass))
    assert (await card.call("subscribe", language="de"))["success"]
    await card.sync()
    return card


async def _brew(hass: HomeAssistant, roxy: SimpleNamespace, card: Card, lines: list[str]) -> None:
    for line in lines:
        roxy.clients[-1].send(line)
    await advance(hass, 5)
    await card.sync()


async def test_before_the_first_shot(card: Card) -> None:
    barista = card.state["barista"]
    assert (barista["shots"], barista["headline"], barista["text"]) == ([], None, None)
    assert barista["beans"] == [
        {
            "id": 1, "name": "Bohnen 1", "named": False, "roast": None, "shots": 0, "good": [],
            "selected": 1,
            "profiles": [
                {"id": 1, "name": "Standard", "named": False, "dose_g": None, "shots": 0}
            ],
        }
    ]
    assert (barista["current"], barista["grind"], barista["grind_step"]) == (1, None, 1.0)
    assert card.state["machine"]["connected"] is True
    assert card.state["machine"]["brewing"] is False


async def test_card_explains_a_missing_connection(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card
) -> None:
    assert (card.state["machine"]["status"], card.state["machine"]["hint"]) == ("connected", None)
    with patch(
        "custom_components.roxy.coordinator.bluetooth.async_ble_device_from_address",
        return_value=None,
    ):
        roxy.clients[0].drop()
        await card.sync()
    assert card.state["machine"]["status"] == "not_found"
    assert "schließe die Roxy-App" in card.state["machine"]["hint"]


async def test_shot_appears(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    await _brew(hass, roxy, card, FITS)
    barista = card.state["barista"]
    assert barista["headline"] == "Mahlgrad passt"
    (shot,) = barista["shots"]
    assert shot == {
        "id": 1,
        "at": shot["at"],
        "beans": 1,
        "profile": 1,
        "confirmed": False,
        "taste": None,
        "strength": "normal",
        "grind": None,
        "dose": 18.0,
        "duration": 25.4,
        "weight": 35.0,
        "target": 36.0,
        "ratio": 1.94,
        "temp": 92.0,
        "brew_temp": 91.5,
        "temp_preview": [91.5] * 20,
        "pressure": 7.0,
        "flow": 1.6,
        "good_range": {"measure": "pressure", "from": 6.0, "to": 9.0},
        "complete": True,
        "grinder": 1,
        "room": {"temp_c": None, "humidity": None},
        "saved": False,
        "name": None,
        "note": None,
    }


async def test_newest_shot_comes_first(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card
) -> None:
    await _brew(hass, roxy, card, COARSE)
    await _brew(hass, roxy, card, FITS)
    assert [shot["pressure"] for shot in card.state["barista"]["shots"]] == [7.0, 4.2]


async def test_live_curve(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    for line in FITS[:5]:
        roxy.clients[-1].send(line)
    await card.sync()
    assert card.state["machine"]["brewing"] is True
    assert card.live[0]["reset"] is True
    assert [event["reset"] for event in card.live[1:]] == [False] * 4
    times = [time for event in card.live for time in event["curve"]["time_s"]]
    assert times == [0, 1, 2, 3, 4]
    assert card.live[-1]["target"] == 36.0


async def test_live_curve_when_opened_during_a_shot(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card, hass_ws_client: Any
) -> None:
    for line in FITS[:5]:
        roxy.clients[-1].send(line)
    second = Card(hass, await hass_ws_client(hass))
    await second.call("subscribe", language="de")
    await second.sync()
    (live,) = second.live
    assert (live["reset"], live["curve"]["time_s"]) == (True, [0, 1, 2, 3, 4])


async def test_very_long_shot_stays_complete(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card
) -> None:
    """Der Parser dünnt lange Kurven aus, danach passt die Zählung nicht mehr."""
    for line in pump_run(7, seconds=450)[:430]:
        roxy.clients[-1].send(line)
    await card.sync()
    start = max(i for i, event in enumerate(card.live) if event["reset"])
    assert start > 0
    times = [time for event in card.live[start:] for time in event["curve"]["time_s"]]
    assert times == sorted(set(times)) and times[-1] >= 428


async def test_shot_details(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    await _brew(hass, roxy, card, REPLAY)
    entry_id = card.state["barista"]["entry_id"]
    details = (await card.call("shot", entry_id=entry_id, shot=1, language="en"))["result"]
    assert details["headline"] == "Grind is right"
    assert details["text"].startswith("The grind is right: 6.4 bar")
    assert set(details["curve"]) == {"time_s", "pressure", "flow", "weight", "temp", "temp_target"}


async def test_rating(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    await _brew(hass, roxy, card, COARSE)
    await _brew(hass, roxy, card, FITS)
    barista = await card.change("rate", shot=2, taste="sour", strength="strong")
    assert (barista["shots"][0]["taste"], barista["shots"][0]["strength"]) == ("sour", "strong")
    assert barista["headline"] == "Brühverhältnis 1:2 → 1:2,4"
    assert hass.states.get("select.roxy_espresso_taste").state == "sour"
    barista = await card.change("rate", shot=1, taste="good")
    assert [shot["taste"] for shot in barista["shots"]] == ["sour", "good"]
    assert barista["beans"][0]["good"] == [1]
    barista = await card.change("rate", shot=2, taste=None)
    assert barista["shots"][0]["taste"] is None


async def test_beans(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    await _brew(hass, roxy, card, FITS)
    await card.change("beans/update", beans=1, name="Brasil", roast="dark")
    await card.change("grind", value=11.5)
    barista = await card.change("beans/add", name="Kenia", roast="light")
    assert [(b["name"], b["roast"], b["shots"]) for b in barista["beans"]] == [
        ("Brasil", "dark", 1),
        ("Kenia", "light", 0),
    ]
    assert (barista["current"], barista["grind"]) == (2, 11.5)
    assert barista["headline"] == "Noch kein Bezug mit diesen Bohnen"
    barista = await card.change("shot/move", shot=1, beans=2)
    assert [b["shots"] for b in barista["beans"]] == [0, 1]
    assert (await card.change("beans/select", beans=1))["current"] == 1
    barista = await card.change("beans/delete", beans=2)
    assert ([b["name"] for b in barista["beans"]], barista["shots"]) == (["Brasil"], [])


async def test_deleting_a_shot(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    await _brew(hass, roxy, card, FITS)
    assert (await card.change("shot/delete", shot=1))["shots"] == []


@pytest.mark.parametrize(
    ("command", "data", "code"),
    [
        ("rate", {"shot": 7, "taste": "sour"}, "not_found"),
        ("shot", {"shot": 7, "language": "de"}, "not_found"),
        ("beans/select", {"beans": 7}, "not_found"),
        ("beans/update", {"beans": 2, "name": "Brasil"}, "name_taken"),
        ("rate", {"shot": 1, "taste": "umami"}, "invalid_format"),
        ("grind", {"value": -1}, "invalid_format"),
    ],
)
async def test_errors(
    hass: HomeAssistant,
    roxy: SimpleNamespace,
    card: Card,
    command: str,
    data: dict[str, Any],
    code: str,
) -> None:
    await card.change("beans/add", name="Brasil")
    await _brew(hass, roxy, card, FITS)
    await card.change("beans/add", name="Kenia")
    answer = await card.call(command, entry_id=roxy.entry.entry_id, **data)
    assert (answer["success"], answer["error"]["code"]) == (False, code)


async def test_reload_keeps_the_card_alive(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card
) -> None:
    await _brew(hass, roxy, card, FITS)
    assert await hass.config_entries.async_unload(roxy.entry.entry_id)
    await card.sync()
    assert "not_ready" in card.state
    answer = await card.call("rate", entry_id=roxy.entry.entry_id, shot=1, taste="sour")
    assert answer["error"]["code"] == "not_ready"
    card.state.clear()
    assert await hass.config_entries.async_setup(roxy.entry.entry_id)
    await card.sync()
    assert len(card.state["barista"]["shots"]) == 1
    await _brew(hass, roxy, card, FITS)
    assert len(card.state["barista"]["shots"]) == 2


async def test_closing_the_card(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    barista: Barista = roxy.entry.runtime_data.barista
    before = len(barista._listeners)
    await card._client.close()
    await hass.async_block_till_done()
    assert len(barista._listeners) == before - 1


async def test_guests_may_look_but_not_change(
    hass: HomeAssistant,
    roxy: SimpleNamespace,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    assert await async_setup_component(hass, "websocket_api", {})
    guest = Card(hass, await hass_ws_client(hass, hass_read_only_access_token))
    assert (await guest.call("subscribe", language="de"))["success"]
    await _brew(hass, roxy, guest, FITS)
    assert len(guest.state["barista"]["shots"]) == 1
    assert guest.state["barista"]["may_change"] is False
    answer = await guest.call("rate", entry_id=roxy.entry.entry_id, shot=1, taste="sour")
    assert answer["error"]["code"] == "unauthorized"
    assert roxy.entry.runtime_data.barista.taste is None


async def test_release_for_the_app(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    """Der Schalter auf der Karte ist derselbe wie „Für Roxy-App freigeben“."""
    hass.config_entries.async_update_entry(roxy.entry, options={"pause_minutes": 5})
    await card.change("release", on=True)
    assert card.state["machine"]["paused"] is True
    assert card.state["machine"]["resume_at"] == roxy.entry.runtime_data.paused_until.isoformat()
    assert hass.states.get(RELEASE).state == "on"
    await card.change("release", on=False)
    assert card.state["machine"]["paused"] is False
    assert card.state["machine"]["resume_at"] is None
    assert hass.states.get(RELEASE).state == "off"


async def test_release_without_end(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    await card.change("release", on=True)
    assert card.state["machine"]["resume_at"] is None
    await advance(hass, 24 * 3600)
    await card.sync()
    assert card.state["machine"]["paused"] is True
    assert hass.states.get(RELEASE).attributes["resume_at"] is None
    await card.change("release", on=False)
    assert card.state["machine"]["paused"] is False


async def test_release_ends_the_running_timer(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card
) -> None:
    """Erst befristet, dann ohne Ende freigegeben: Die alte Frist gilt nicht mehr."""
    hass.config_entries.async_update_entry(roxy.entry, options={"pause_minutes": 5})
    await card.change("release", on=True)
    hass.config_entries.async_update_entry(roxy.entry, options={"pause_minutes": 0})
    await card.change("release", on=True)
    await advance(hass, 3600)
    assert hass.states.get(RELEASE).state == "on"


async def test_saving_and_repeating(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card
) -> None:
    await card.change("grind", value=11)
    await _brew(hass, roxy, card, FITS)
    barista = await card.change("shot/update", shot=1, saved=True, name="Sonntag", note="langsam")
    shot = barista["shots"][0]
    assert (shot["saved"], shot["name"], shot["note"]) == (True, "Sonntag", "langsam")
    await card.change("grind", value=14)
    barista = await card.change("shot/repeat", shot=1)
    assert (barista["repeat"], barista["grind"]) == (1, 11)
    assert barista["headline"] == "Wiederholen: Mahlgrad 11 · 92 °C · 1:2"
    assert (await card.change("shot/repeat", shot=None))["repeat"] is None


async def test_correcting_a_shot(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card
) -> None:
    await _brew(hass, roxy, card, FITS)
    await card.change("beans/add", name="Kenia")
    barista = await card.change("shot/update", shot=1, beans=2, grind=12.5)
    shot = barista["shots"][0]
    assert (shot["beans"], shot["grind"], shot["saved"]) == (2, 12.5, False)
    assert (await card.change("shot/update", shot=1, grind=None))["shots"][0]["grind"] is None
    answer = await card.call("shot/update", entry_id=roxy.entry.entry_id, shot=1, beans=99)
    assert answer["error"]["code"] == "not_found"


async def test_good_shot_of_each_grinder(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card
) -> None:
    """Die Karte vergleicht nur Bezüge derselben Mühle und braucht deshalb zu jeder die Vorlage."""
    await _brew(hass, roxy, card, FITS)
    barista = await card.change("rate", shot=1, taste="good")
    assert barista["beans"][0]["good"] == [1]
    await card.change("grinder/add", name="Niche")
    await _brew(hass, roxy, card, FITS)
    barista = await card.change("rate", shot=2, taste="good")
    assert barista["beans"][0]["good"] == [1, 2]
    # Ein gleicher Bezug ohne Bewertung ist nicht die Vorlage.
    await _brew(hass, roxy, card, FITS)
    assert card.state["barista"]["beans"][0]["good"] == [1, 2]
    barista = await card.change("grinder/delete", grinder=1)
    assert barista["beans"][0]["good"] == [2]


async def test_grinders(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    assert card.state["barista"]["grinders"] == [
        {
            "id": 1, "name": "Mühle 1", "named": False, "grind_step": 1.0,
            "finer_is_smaller": True, "shots": 0,
        }
    ]
    await _brew(hass, roxy, card, FITS)
    barista = await card.change(
        "grinder/add", name="Niche", grind_step=0.5, finer_is_smaller=False
    )
    assert (barista["grinder"], barista["grind_step"]) == (2, 0.5)
    assert barista["grinders"][1] == {
        "id": 2, "name": "Niche", "named": True, "grind_step": 0.5,
        "finer_is_smaller": False, "shots": 0,
    }
    assert barista["grinders"][0]["shots"] == 1
    barista = await card.change("shot/update", shot=1, grinder=2)
    assert barista["shots"][0]["grinder"] == 2
    barista = await card.change("grinder/update", grinder=1, name="Eureka", grind_step=0.25)
    assert (barista["grinders"][0]["name"], barista["grinders"][0]["grind_step"]) == ("Eureka", 0.25)
    entry_id = roxy.entry.entry_id
    answer = await card.call("grinder/update", entry_id=entry_id, grinder=1, name="niche")
    assert answer["error"]["code"] == "name_taken"
    assert (await card.change("grinder/select", grinder=1))["grinder"] == 1
    barista = await card.change("grinder/delete", grinder=2)
    assert [g["id"] for g in barista["grinders"]] == [1]
    assert barista["shots"][0]["grinder"] is None
    answer = await card.call("grinder/add", entry_id=entry_id, grind_step=0)
    assert answer["error"]["code"] == "invalid_format"


async def test_room(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    assert card.state["room"] == {"type": "room", "temp_c": None, "humidity": None}
    hass.states.async_set("sensor.feuchte", "48", {"unit_of_measurement": "%"})
    hass.config_entries.async_update_entry(roxy.entry, options={"room_humidity": "sensor.feuchte"})
    await card.sync()
    assert card.state["room"]["humidity"] == 48
    await _brew(hass, roxy, card, FITS)
    assert card.state["barista"]["shots"][0]["room"] == {"temp_c": None, "humidity": 48}
    hass.states.async_set("sensor.feuchte", "70", {"unit_of_measurement": "%"})
    await card.sync()
    assert card.state["room"]["humidity"] == 70
    assert "Die Luft ist jetzt feuchter" in card.state["barista"]["text"]


async def test_one_tap_assignment_and_save_of_an_earlier_shot(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card, hass_storage: dict[str, Any]
) -> None:
    await card.change("beans/add", name="Brasil")
    await card.change("profile/set", beans=1, profile=1, name="Espresso", dose_g=18)
    await card.change("grind", value=11)
    state = await card.change("profile/set", beans=1, name="Café Crème", dose_g=15)
    assert state["beans"][0]["selected"] == 2 and state["prepared"]
    await card.change("grind", value=16)
    await _brew(hass, roxy, card, FITS)
    await _brew(hass, roxy, card, COARSE)
    await _brew(hass, roxy, card, FITS)
    assert [s["confirmed"] for s in card.state["barista"]["shots"]] == [False, False, True]
    await card.change("shot/update", shot=2, saved=True, name="Mittag", note="Süß")
    key = f"roxy.{roxy.entry.entry_id}"
    assert hass_storage[key]["data"]["shots"][1]["note"] == "Süß"
    await card.change("shot/assign", shot=2, beans=1, profile=1)
    state = await card.change("shot/assign", shot=3, beans=1, profile=2)
    assert (state["grind"], state["prepared"]) == (16, False)
    last, earlier, first = state["shots"]
    assert last["confirmed"] and earlier["confirmed"]
    assert last["profile"] == first["profile"] == 2 and not last["saved"]
    assert (earlier["profile"], earlier["grind"], earlier["dose"]) == (1, 11, 18)
    assert earlier["name"] == "Mittag" and earlier["saved"] and earlier["note"] == "Süß"
    assert hass_storage[key]["data"]["shots"][1]["profile"] == 1
    # Veraltete zweite Karte darf eine bestätigte Wahl nicht überschreiben.
    answer = await card.call(
        "shot/assign", entry_id=roxy.entry.entry_id, shot=2, beans=1, profile=2
    )
    assert not answer["success"]
    assert await hass.config_entries.async_reload(roxy.entry.entry_id)
    await card.sync()
    assert card.state["barista"]["shots"] == state["shots"]


async def test_undo_assignment_restores_original_and_preserves_next_selection(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card, hass_storage: dict[str, Any]
) -> None:
    await card.change("beans/add", name="Brasil")
    await card.change("profile/set", beans=1, profile=1, name="Espresso", dose_g=18)
    await card.change("grind", value=11)
    await card.change("profile/set", beans=1, name="Café Crème", dose_g=15)
    await card.change("grind", value=16)
    await _brew(hass, roxy, card, FITS)
    await _brew(hass, roxy, card, REPLAY)
    state = await card.change("shot/update", shot=2, saved=True, note="Frühstück")
    original = state["shots"][0]
    assert not original["confirmed"]
    state = await card.change("shot/assign", shot=2, beans=1, profile=1)
    assert state["undoable"] == 2 and state["grind"] == 11
    state = await card.change("shot/undo", shot=2)
    assert state["shots"][0] == original
    assert state["undoable"] is None and state["grind"] == 16
    assert not hass_storage[f"roxy.{roxy.entry.entry_id}"]["data"]["shots"][-1]["confirmed"]
    await card.change("shot/assign", shot=2, beans=1, profile=2)
    await card.change("beans/add", name="Kenia")
    state = await card.change("shot/undo", shot=2)
    assert state["shots"][0] == original
    assert state["prepared"] and state["current"] == 2


async def test_stale_undo_cannot_overwrite_edits(hass: HomeAssistant, roxy: SimpleNamespace, card: Card) -> None:
    await _brew(hass, roxy, card, FITS)
    await card.change("shot/assign", shot=1, beans=1, profile=1)
    state = await card.change("shot/update", shot=1, saved=True, name="Favorit")
    assert state["undoable"] is None
    result = await card.call("shot/undo", shot=1, entry_id=roxy.entry.entry_id)
    assert not result["success"]
    assert roxy.entry.runtime_data.barista.shot(1).name == "Favorit"


async def test_start_of_shot_fixes_the_selection_even_during_finalization(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card
) -> None:
    await card.change("beans/add", name="Kenia")
    await card.change("grind", value=12)
    await _brew(hass, roxy, card, pump_run(0.1))  # Spülen zählt nicht
    assert card.state["barista"]["prepared"]
    for line in FITS[:3]:
        roxy.clients[0].send(line)
    await card.change("beans/add", name="Brasil")
    await card.change("grind", value=10)
    for line in FITS[3:]:
        roxy.clients[0].send(line)
    state = await card.change("profile/set", beans=2, name="Crème", dose_g=15)
    assert not state["shots"]
    await advance(hass, 5)
    await card.sync()
    assert card.live[-1]["beans"] == 1
    state = card.state["barista"]
    shot = state["shots"][0]
    assert (shot["beans"], shot["grind"], shot["confirmed"]) == (1, 12, True)
    assert state["prepared"] and state["current"] == 2
    await _brew(hass, roxy, card, FITS)
    second = card.state["barista"]["shots"][0]
    assert (second["beans"], second["profile"], second["dose"]) == (2, 2, 15)
    assert second["confirmed"] and not card.state["barista"]["prepared"]
    # Dieselbe Wahl antippen gilt ebenfalls für genau eine weitere Tasse.
    await card.change("beans/select", beans=2, profile=2)
    await _brew(hass, roxy, card, FITS)
    assert card.state["barista"]["shots"][0]["confirmed"]


async def test_profile_selection_and_corrections(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card
) -> None:
    await card.change("profile/set", beans=1, name="Crème", dose_g=15)
    await _brew(hass, roxy, card, FITS)
    await card.change("rate", shot=1, taste="good")
    await card.change("beans/select", beans=1, profile=1)
    await _brew(hass, roxy, card, COARSE)
    state = await card.change("rate", shot=2, taste="good")
    assert set(state["beans"][0]["good"]) == {1, 2}
    state = await card.change("shot/update", shot=2, beans=1, profile=2, saved=True)
    assert state["shots"][0]["dose"] == 15
    assert state["beans"][0]["good"] == [2]
    await card.change("profile/delete", beans=1, profile=1)
    for command, args, expected in (
        ("beans/select", {"profile": 1}, "not_found"),
        ("profile/delete", {"profile": 2}, "not_found"),
        ("profile/set", {"name": "  cRèMe ", "dose_g": 18}, "name_taken"),
        ("profile/set", {"name": "Test", "dose_g": 0}, "invalid_format"),
        ("profile/set", {"name": "   ", "dose_g": None}, "invalid_format"),
        ("shot/assign", {"shot": True, "profile": 2}, "invalid_format"),
    ):
        result = await card.call(command, entry_id=roxy.entry.entry_id, beans=1, **args)
        assert result["error"]["code"] == expected


async def test_temperature_and_changing_targets_live_and_in_history(
    hass: HomeAssistant, roxy: SimpleNamespace, card: Card
) -> None:
    lines = FITS[:10] + pump_run(7, temp=95)[10:]
    await _brew(hass, roxy, card, lines)
    details = await card.call("shot", entry_id=roxy.entry.entry_id, shot=1, language="de")
    curve = details["result"]["curve"]
    for key in ("temp", "temp_target"):
        assert [v for event in card.live for v in event["curve"][key]] == curve[key]
        assert len(curve[key]) == len(curve["time_s"])
    assert curve["temp"] == [91.5] * 10 + [94.5] * 16
    assert curve["temp_target"] == [92] * 10 + [95] * 16
    preview = card.state["barista"]["shots"][0]["temp_preview"]
    assert len(preview) == 20
    assert (preview[0], preview[-1]) == (91.5, 94.5)
    # Bei früheren Aufzeichnungen gibt es nur den Sollwert der Hauptstufe.
    roxy.entry.runtime_data.barista.shot(1).curve.pop("temp_target")
    legacy = await card.call("shot", entry_id=roxy.entry.entry_id, shot=1, language="de")
    assert legacy["result"]["curve"]["temp"] == curve["temp"]
    assert legacy["result"]["curve"]["temp_target"] == [95] * 26
