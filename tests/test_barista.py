"""Der Barista: merkt sich Bezüge und Rückmeldungen und gibt den passenden Rat."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.roxy.advice import Lever, Roast, Strength, Taste
from custom_components.roxy.barista import Barista, NameTaken
from custom_components.roxy.const import DOMAIN

from .common import MockConfigEntry, play, pump_run

COARSE = pump_run(4.2)
FITS = pump_run(7)
FINE = pump_run(9.6)


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def barista(hass: HomeAssistant, entry: MockConfigEntry) -> Barista:
    return Barista(hass, entry)


def brew(barista: Barista, lines: list[str], at: datetime | None = None) -> None:
    barista.async_add_shot(play(lines), at or dt_util.utcnow())


def rate(barista: Barista, taste: Taste, strength: Strength = Strength.NORMAL) -> str:
    barista.async_rate(taste, strength)
    return barista.answer("de")


def test_nothing_to_say_before_the_first_shot(barista: Barista) -> None:
    assert barista.advice is None
    assert barista.headline("de") is None
    assert barista.text("de") is None
    assert barista.review("de") == "Ich habe noch keinen Bezug mitgelesen."


def test_rule_of_thumb_without_a_shot(barista: Barista) -> None:
    answer = rate(barista, Taste.SOUR)
    assert answer.startswith("Ich habe noch keinen Bezug mitgelesen. Als Faustregel hilft: ")


def test_judges_the_grind_without_feedback(barista: Barista) -> None:
    brew(barista, COARSE)
    assert barista.headline("de") == "Eine Stufe feiner mahlen"
    assert "Der Druck lag nur bei 4,2 bar" in barista.text("de")
    brew(barista, FITS)
    assert barista.headline("de") == "Mahlgrad passt"


def test_answers_a_complaint(barista: Barista) -> None:
    brew(barista, FITS)
    answer = rate(barista, Taste.SOUR)
    assert barista.taste is Taste.SOUR
    assert "Mein Vorschlag: das Brühverhältnis von 1 zu 2 auf 1 zu 2,2 stellen" in answer
    assert answer == barista.text("de")
    assert barista.headline("de") == "Brühverhältnis 1:2 → 1:2,2"
    assert barista.headline("en") == "Brew ratio 1:2 → 1:2.2"


def test_strength_changes_the_step(barista: Barista) -> None:
    brew(barista, pump_run(7, target=30))
    steps = []
    for strength in Strength:
        barista.async_rate(Taste.BURNT, strength)
        steps.append(barista.advice.primary.after)
    assert steps == sorted(steps, reverse=True) and len(set(steps)) == 3


def test_feedback_can_be_withdrawn(barista: Barista) -> None:
    brew(barista, FITS)
    rate(barista, Taste.SOUR)
    barista.async_rate(None)
    assert barista.taste is None
    assert barista.headline("de") == "Mahlgrad passt"


def test_new_shot_waits_for_new_feedback(barista: Barista) -> None:
    brew(barista, COARSE)
    rate(barista, Taste.SOUR, Strength.STRONG)
    brew(barista, FITS)
    assert barista.taste is None
    assert barista.strength is Strength.NORMAL
    assert barista.headline("de") == "Mahlgrad passt"


def test_learns_from_earlier_feedback(barista: Barista) -> None:
    """Mit 12 zu sauer, mit 10 zu bitter: Die Lösung liegt dazwischen."""
    barista.async_set_grind(12)
    brew(barista, COARSE)
    rate(barista, Taste.SOUR, Strength.STRONG)
    assert barista.advice.primary.after == 10
    barista.async_set_grind(10)
    brew(barista, FINE)
    rate(barista, Taste.BITTER, Strength.STRONG)
    assert (barista.advice.primary.lever, barista.advice.primary.after) == (Lever.COARSER, 11)


def test_second_opinion_replaces_the_first(barista: Barista) -> None:
    """Versprochen oder nachgeschmeckt: Es zählt nur die letzte Rückmeldung zu einem Bezug."""
    brew(barista, FITS)
    rate(barista, Taste.SOUR)
    rate(barista, Taste.GOOD)
    brew(barista, FITS)
    assert [rating.taste for rating in barista.history] == [Taste.GOOD]


def test_shot_without_feedback_teaches_nothing(barista: Barista) -> None:
    brew(barista, COARSE)
    brew(barista, FITS)
    assert barista.history == []


def test_returns_to_the_last_good_shot(barista: Barista) -> None:
    brew(barista, pump_run(7, temp=92))
    rate(barista, Taste.GOOD)
    brew(barista, pump_run(7, temp=95))
    assert "Dein letzter guter Bezug lief mit anderen Einstellungen." in rate(barista, Taste.BITTER)
    assert barista.headline("de") == "Temperatur 95 → 92 °C"


# ---------------------------------------------------------------------- Mühle, Bohnen, Optionen


def test_grinder_setting_belongs_to_the_shot(barista: Barista) -> None:
    """Wer dem Rat folgt und den neuen Wert einträgt, darf nicht gleich den nächsten bekommen."""
    barista.async_set_grind(12)
    brew(barista, COARSE)
    assert barista.headline("de") == "Feiner mahlen: 12 → 11"
    barista.async_set_grind(11)
    assert barista.grind == 11
    assert barista.headline("de") == "Feiner mahlen: 12 → 11"
    brew(barista, COARSE)
    assert barista.headline("de") == "Feiner mahlen: 11 → 10"


def test_first_grinder_setting_counts_for_the_last_shot(barista: Barista) -> None:
    brew(barista, COARSE)
    barista.async_set_grind(12)
    assert barista.headline("de") == "Feiner mahlen: 12 → 11"


def test_roast_counts_immediately(barista: Barista) -> None:
    brew(barista, pump_run(5.5))
    assert barista.headline("de") == "Mahlgrad eher grob"
    barista.async_set_roast(Roast.LIGHT)
    assert barista.roast is Roast.LIGHT
    assert barista.headline("de") == "Mahlgrad passt"


def test_options_count_immediately(
    hass: HomeAssistant, entry: MockConfigEntry, barista: Barista
) -> None:
    barista.async_set_grind(12)
    brew(barista, COARSE)
    hass.config_entries.async_update_entry(
        entry, options={"dose_g": 12, "finer_is_smaller": False, "grind_step": 0.5}
    )
    assert barista.headline("de") == "Feiner mahlen: 12 → 12,5"
    assert "das ist 1 zu 2,9" in barista.review("de")


# ---------------------------------------------------------------------- Historie


def test_shot_keeps_its_dose(hass: HomeAssistant, entry: MockConfigEntry, barista: Barista) -> None:
    """Wer das Sieb wechselt, darf damit die alten Bezüge nicht umrechnen."""
    hass.config_entries.async_update_entry(entry, options={"dose_g": 18})
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    hass.config_entries.async_update_entry(entry, options={"dose_g": 9})
    assert "das ist 1 zu 1,9" in barista.review("de")
    brew(barista, pump_run(7, 18, target=18))
    assert "das ist 1 zu 2." in barista.review("de")
    assert [rating.brew.ratio for rating in barista.history] == [2.0]


def test_first_dose_counts_for_earlier_shots(
    hass: HomeAssistant, entry: MockConfigEntry, barista: Barista
) -> None:
    """Bis zur ersten Angabe gilt nur die Vorgabe, die stimmte dann wohl auch vorher nicht."""
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    hass.config_entries.async_update_entry(entry, options={"dose_g": 12})
    brew(barista, FITS)
    assert [rating.brew.ratio for rating in barista.history] == [3.0]


def test_shot_keeps_the_roast_of_its_beans(barista: Barista) -> None:
    barista.async_set_roast(Roast.DARK)
    brew(barista, FITS)
    barista.async_new_beans("Brasil")
    barista.async_set_roast(Roast.LIGHT)
    assert [barista.brew(shot).setup.roast for shot in barista.shots] == [Roast.DARK]


def test_every_shot_is_kept(barista: Barista) -> None:
    barista.async_set_grind(12)
    brew(barista, COARSE)
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    assert [(s.taste, s.grind) for s in barista.shots] == [(None, 12), (Taste.GOOD, 12)]
    assert set(barista.shots[0].curve) == {"time_s", "pressure", "flow", "weight", "temp", "temp_target"}


def test_long_curves_are_thinned(barista: Barista) -> None:
    brew(barista, pump_run(7, seconds=250))
    curve = barista.shots[0].curve
    assert {len(values) for values in curve.values()} == {len(curve["time_s"])}
    assert 50 <= len(curve["time_s"]) <= 101
    assert (curve["time_s"][0], curve["time_s"][-1]) == (0, 250)


def test_older_shot_can_be_rated(barista: Barista) -> None:
    """Zwei Tassen nacheinander, bewertet wird erst danach."""
    brew(barista, COARSE)
    brew(barista, FITS)
    first, second = barista.shots
    barista.async_rate(Taste.SOUR, shot_id=first.id)
    assert barista.taste is None
    assert barista.headline_on(barista.shots[0], "de") == "Eine Stufe feiner mahlen"
    # Der Rat dazu kam zu spät, der zweite Bezug hat ihn also nicht widerlegt.
    assert [(r.taste, r.change) for r in barista.history] == [(Taste.SOUR, None)]


def test_shot_can_be_deleted(barista: Barista) -> None:
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    brew(barista, COARSE)
    barista.async_delete_shot(barista.shots[-1].id)
    assert barista.taste is Taste.GOOD
    assert barista.headline("de") == "So lassen"
    with pytest.raises(KeyError):
        barista.async_delete_shot(99)


def test_old_shots_make_room(barista: Barista) -> None:
    """Das Rezept einer lange nicht getrunkenen Sorte bleibt trotzdem."""
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    first = barista.current.id
    good = barista.shots[0].id
    brew(barista, COARSE)
    barista.async_new_beans("Brasil")
    for _ in range(150):
        brew(barista, FITS)
    assert len(barista.shots) == 100
    assert barista.shots[0].id == good
    barista.async_select_beans(first)
    assert barista.headline("de") == "Zuletzt gut: 92 °C · 1:2"


# ---------------------------------------------------------------------- Bohnen


def test_starts_with_unnamed_beans(barista: Barista) -> None:
    (beans,) = barista.beans
    assert barista.current == beans
    assert (barista.name(beans, "de"), barista.name(beans, "en")) == ("Bohnen 1", "Beans 1")


def test_new_beans_start_over(barista: Barista) -> None:
    barista.async_set_grind(12)
    barista.async_set_roast(Roast.DARK)
    for _ in range(2):
        brew(barista, FITS)
        rate(barista, Taste.BITTER)
    beans = barista.async_new_beans()
    assert barista.current == beans
    assert barista.name(beans, "de") == "Bohnen 2"
    assert barista.history == []
    assert (barista.grind, barista.roast) == (12, None)  # die Mühle steht noch so
    assert barista.headline("de") == "Noch kein Bezug mit diesen Bohnen"
    assert barista.text("de") == "Zu Bohnen 2 kenne ich noch keinen Bezug."
    brew(barista, FITS)
    assert barista.history == []
    assert barista.headline("de") == "Mahlgrad passt"


def test_unused_beans_are_reused(barista: Barista) -> None:
    """Zweimal „Neue Bohnen“ gesagt oder nach der Installation gleich benannt."""
    barista.async_set_roast(Roast.LIGHT)
    barista.async_new_beans()
    barista.async_new_beans("Brasil")
    assert [(b.name, b.roast) for b in barista.beans] == [("Brasil", Roast.LIGHT)]
    barista.async_new_beans("Kenia")  # Brasil ist benannt, also gewollt
    assert [b.name for b in barista.beans] == ["Brasil", "Kenia"]


def test_new_beans_with_a_known_name(barista: Barista) -> None:
    barista.async_new_beans("Brasil")
    brew(barista, FITS)
    barista.async_new_beans("Kenia")
    assert barista.async_new_beans("brasil").name == "Brasil"
    assert barista.current.name == "Brasil"
    assert len(barista.beans) == 2


def test_beans_bring_back_their_recipe(barista: Barista) -> None:
    barista.async_new_beans("Brasil")
    barista.async_set_grind(11)
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    brasil = barista.current.id
    barista.async_new_beans("Kenia")
    barista.async_set_grind(9)
    brew(barista, pump_run(7, temp=95))
    rate(barista, Taste.SOUR)

    barista.async_select_beans(brasil)
    assert barista.grind == 11
    assert barista.headline("de") == "Zuletzt gut: Mahlgrad 11 · 92 °C · 1:2"
    assert barista.text("de") == (
        "Dein letzter guter Bezug mit Brasil lief mit Mahlgrad 11, 92 Grad "
        "und einem Brühverhältnis von 1 zu 2. Stell alles wieder so ein."
    )
    assert barista.review("de") == barista.text("de")
    assert [r.taste for r in barista.history] == [Taste.GOOD]
    brew(barista, pump_run(7, temp=95))
    assert "Temperatur 95 → 92 °C" == (rate(barista, Taste.SOUR) and barista.headline("de"))


def test_beans_bring_back_the_last_advice(barista: Barista) -> None:
    barista.async_set_grind(12)
    brew(barista, COARSE)
    rate(barista, Taste.SOUR)
    first = barista.current.id
    barista.async_new_beans("Kenia")
    brew(barista, FITS)
    barista.async_select_beans(first)
    assert barista.headline("de") == "Feiner mahlen: 12 → 11"
    assert barista.text("de").startswith("Zuletzt mit Bohnen 1: Der Druck lag nur bei 4,2 bar")


def test_unrated_beans_do_not_ask_for_the_old_taste(barista: Barista) -> None:
    """Eine Rückmeldung gälte jetzt dem Kaffee, der zuletzt lief."""
    brew(barista, FITS)
    first = barista.current.id
    barista.async_new_beans("Kenia")
    brew(barista, FITS)
    barista.async_select_beans(first)
    assert barista.text("de") == (
        "Zuletzt mit Bohnen 1: Der Mahlgrad passt: 7 bar, gut sind 6 bis 9."
    )


def test_recall_works_without_a_change(barista: Barista) -> None:
    assert barista.recall("de") == "Zu Bohnen 1 kenne ich noch keinen Bezug."
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    assert barista.recall("de").startswith("Dein letzter guter Bezug mit Bohnen 1 lief mit")


def test_good_recipe_that_failed_since_is_not_brought_back(barista: Barista) -> None:
    for taste in (Taste.GOOD, Taste.SOUR):
        brew(barista, FITS)
        rate(barista, taste)
    first = barista.current.id
    barista.async_new_beans("Kenia")
    barista.async_select_beans(first)
    # Zuletzt lief ohnehin noch der alte Kaffee, es ist also wie vorher.
    assert barista.headline("de") == "Brühverhältnis 1:2 → 1:2,2"
    barista.async_new_beans("Peru")
    brew(barista, FITS)
    barista.async_select_beans(first)
    assert barista.headline("de") == "Brühverhältnis 1:2 → 1:2,2"


def test_feedback_after_changing_beans_belongs_to_the_last_shot(barista: Barista) -> None:
    barista.async_new_beans("Brasil")
    brew(barista, FITS)
    barista.async_new_beans("Kenia")
    answer = rate(barista, Taste.SOUR)
    assert answer.startswith("Der letzte Bezug lief noch mit Brasil. Der Mahlgrad passt: 7 bar")
    assert barista.shots[-1].taste is Taste.SOUR
    assert barista.history == []


def test_shot_can_be_moved_to_other_beans(barista: Barista) -> None:
    """Bohnen gewechselt, aber erst nach dem Bezug daran gedacht."""
    barista.async_set_grind(12)
    brew(barista, COARSE)
    rate(barista, Taste.SOUR)
    first = barista.current.id
    barista.async_new_beans("Kenia")
    brew(barista, FITS)
    barista.async_move_shot(barista.shots[-1].id, first)
    barista.async_select_beans(first)
    assert {shot.beans for shot in barista.shots} == {first}
    assert [r.change.lever for r in barista.history] == [Lever.FINER]
    with pytest.raises(KeyError):
        barista.async_move_shot(barista.shots[-1].id, 99)


def test_beans_can_be_renamed(barista: Barista) -> None:
    first = barista.current.id
    barista.async_update_beans(first, name="  Brasil  ", roast=Roast.DARK)
    assert (barista.current.name, barista.roast) == ("Brasil", Roast.DARK)
    barista.async_update_beans(first, name="brasil")
    assert (barista.current.name, barista.roast) == ("brasil", Roast.DARK)
    barista.async_new_beans("Kenia")
    for taken in ("Brasil", " BRASIL"):
        with pytest.raises(NameTaken):
            barista.async_update_beans(barista.current.id, name=taken)
    barista.async_update_beans(first, name=" ")
    assert barista.name(barista.beans[0], "de") == "Bohnen 1"
    with pytest.raises(NameTaken):
        barista.async_update_beans(barista.current.id, name="Bohnen 1")


def test_beans_can_be_deleted(barista: Barista) -> None:
    barista.async_new_beans("Brasil")
    brew(barista, FITS)
    brasil = barista.current.id
    barista.async_new_beans("Kenia")
    brew(barista, COARSE)
    barista.async_delete_beans(barista.current.id)
    assert (barista.current.id, len(barista.shots)) == (brasil, 1)
    barista.async_delete_beans(brasil)
    assert barista.shots == []
    assert [barista.name(b, "de") for b in barista.beans] == ["Bohnen 1"]
    assert barista.headline("de") is None


@pytest.mark.parametrize(
    ("said", "found"),
    [
        ("Brasil Santos", "Brasil Santos"),
        ("brasil santos", "Brasil Santos"),
        ("Santos", "Brasil Santos"),
        ("Brasil Santoß", "Brasil Santos"),
        ("Kenya", "Kenia"),
        ("Bohnen 1", None),
        ("Lavazza", None),
        ("a", None),
        ("", None),
    ],
)
def test_finds_beans_by_name(barista: Barista, said: str, found: str | None) -> None:
    barista.async_new_beans("Brasil Santos")
    barista.async_new_beans("Kenia")
    beans = barista.find_beans(said)
    assert (beans and beans.name) == found


# ---------------------------------------------------------------------- Rückblick


def test_review_describes_the_last_shot(barista: Barista) -> None:
    brew(barista, pump_run(7, 35))
    assert barista.review("de") == (
        "Der letzte Bezug: 35 Gramm in 25 Sekunden, das ist 1 zu 1,9. "
        "Der Mahlgrad passt: 7 bar, gut sind 6 bis 9. "
        "Schmeckt er dir nicht, sag zum Beispiel „Kaffee zu sauer“."
    )
    rate(barista, Taste.SOUR)
    assert "Mein Vorschlag" in barista.review("de")


async def test_old_shot_is_dated(hass: HomeAssistant, barista: Barista) -> None:
    """War HA für die App getrennt, kennt es den letzten Kaffee nicht. Das muss man merken."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    at = dt_util.now().replace(hour=8, minute=5, second=0, microsecond=0) - timedelta(days=1)
    brew(barista, FITS, dt_util.as_utc(at))
    prefix = "Der letzte Bezug, den ich kenne, lief gestern um 8:05 Uhr. "
    assert rate(barista, Taste.SOUR).startswith(f"{prefix}Der Mahlgrad passt: 7 bar")
    assert not barista.text("de").startswith("Der letzte Bezug")
    assert barista.review("de").startswith(f"{prefix}Es waren 35 Gramm in 25 Sekunden, ")


# ---------------------------------------------------------------------- Speichern


async def _restarted(hass: HomeAssistant, entry: MockConfigEntry, barista: Barista) -> Barista:
    await barista.async_save()
    after = Barista(hass, entry)
    await after.async_load()
    return after


async def test_survives_a_restart(
    hass: HomeAssistant, entry: MockConfigEntry, barista: Barista
) -> None:
    barista.async_set_grind(12)
    barista.async_set_roast(Roast.LIGHT)
    for lines, taste in ((COARSE, Taste.SOUR), (FITS, Taste.GOOD), (FINE, Taste.BITTER)):
        brew(barista, lines)
        rate(barista, taste, Strength.MILD)
    after = await _restarted(hass, entry, barista)
    assert after.history == barista.history != []
    assert after.advice == barista.advice
    assert after.last_shot_at == barista.last_shot_at
    assert (after.taste, after.strength) == (Taste.BITTER, Strength.MILD)
    assert (after.grind, after.roast) == (12, Roast.LIGHT)
    assert after.shots == barista.shots


async def test_beans_survive_a_restart(
    hass: HomeAssistant, entry: MockConfigEntry, barista: Barista
) -> None:
    barista.async_new_beans("Brasil", Roast.DARK)
    barista.async_set_grind(11)
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    barista.async_new_beans("Kenia")
    brew(barista, FITS)
    after = await _restarted(hass, entry, barista)
    assert (after.beans, after.current) == (barista.beans, barista.current)
    assert after.grind == 11
    after.async_select_beans(after.beans[0].id)
    assert after.headline("de") == "Zuletzt gut: Mahlgrad 11 · 92 °C · 1:2"
    brew(after, FITS)
    assert len({shot.id for shot in after.shots}) == 3


async def test_empty_barista_survives_a_restart(
    hass: HomeAssistant, entry: MockConfigEntry, barista: Barista
) -> None:
    after = await _restarted(hass, entry, barista)
    assert (after.advice, after.grind, after.roast, after.history) == (None, None, None, [])


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"shot": {"at": "gestern"}},
        {"shot": None, "taste": None, "strength": 0, "grind": None, "roast": None, "feedback": []},
        {"beans": [], "current": 1, "grind": None, "shots": [], "next_shot": 1},
        [],
    ],
)
async def test_incompatible_storage_is_ignored(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    entry: MockConfigEntry,
    barista: Barista,
    data: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    key = f"roxy.{entry.entry_id}"
    hass_storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": data}
    await barista.async_load()
    assert (barista.advice, barista.history) == (None, [])
    assert "Gespeicherte Rückmeldungen" in caplog.text


async def test_remembers_only_recent_feedback(
    hass: HomeAssistant, entry: MockConfigEntry, barista: Barista
) -> None:
    for _ in range(50):
        brew(barista, FITS)
        rate(barista, Taste.SOUR)
    assert len(barista.history) == 20


async def test_removes_its_data(
    hass: HomeAssistant, hass_storage: dict[str, Any], entry: MockConfigEntry, barista: Barista
) -> None:
    brew(barista, FITS)
    await barista.async_save()
    assert f"roxy.{entry.entry_id}" in hass_storage
    await barista.async_remove()
    assert f"roxy.{entry.entry_id}" not in hass_storage


def test_tells_listeners_about_every_change(barista: Barista) -> None:
    calls = []
    remove = barista.async_add_listener(lambda: calls.append(barista.headline("de")))
    brew(barista, FITS)
    rate(barista, Taste.SOUR)
    barista.async_set_grind(12)
    barista.async_set_roast(Roast.DARK)
    barista.async_new_beans()
    assert len(calls) == 5
    assert calls[:2] == ["Mahlgrad passt", "Brühverhältnis 1:2 → 1:2,2"]
    remove()
    brew(barista, FITS)
    assert len(calls) == 5


def test_beans_never_share_a_name(barista: Barista) -> None:
    """Unbenannte Bohnen heißen nach ihrer Nummer. So kann man auch selbst welche nennen."""
    barista.async_new_beans("Bohnen 3")
    barista.async_new_beans("Beans 4")
    barista.async_new_beans()
    assert barista.name(barista.current, "de") == "Bohnen 5"

    first = barista.beans[0]
    barista.async_update_beans(first.id, name="Peru")
    barista.async_update_beans(barista.current.id, name="Bohnen 1")
    with pytest.raises(NameTaken):
        barista.async_update_beans(first.id, name=None)


async def test_first_dose_stays_with_earlier_shots(
    hass: HomeAssistant, entry: MockConfigEntry, barista: Barista
) -> None:
    """Nur die erste Angabe gilt rückwirkend, ein anderes Sieb danach nicht mehr."""
    brew(barista, FITS)
    hass.config_entries.async_update_entry(entry, options={"dose_g": 12})
    barista.async_options_updated()
    hass.config_entries.async_update_entry(entry, options={"dose_g": 9})
    barista.async_options_updated()
    assert barista.brew(barista.last_shot).setup.dose_g == 12
    assert barista.shots[-1].dose_g == 12


async def test_first_dose_while_unloaded(
    hass: HomeAssistant, entry: MockConfigEntry, barista: Barista
) -> None:
    brew(barista, FITS)
    await barista.async_save()
    hass.config_entries.async_update_entry(entry, options={"dose_g": 12})
    loaded = Barista(hass, entry)
    await loaded.async_load()
    assert loaded.shots[-1].dose_g == 12
