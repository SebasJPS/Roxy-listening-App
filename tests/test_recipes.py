"""Bezüge speichern und wiederholen, mehrere Mühlen."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest
from homeassistant.core import HomeAssistant

from custom_components.roxy.advice import Lever, Taste
from custom_components.roxy.barista import Barista, NameTaken

from .common import MockConfigEntry, pump_run
from .test_barista import (  # noqa: F401
    COARSE,
    FITS,
    _restarted,
    barista,
    brew,
    entry,
    rate,
)

# ---------------------------------------------------------------------- Speichern


def test_save_a_shot(barista: Barista) -> None:
    brew(barista, FITS)
    assert (barista.shots[0].saved, barista.shots[0].name) == (False, None)
    barista.async_update_shot(1, saved=True, name="  Sonntag  Brasil ", note=" 8 s  Preinfusion\nKaffee gewogen ")
    shot = barista.shots[0]
    assert (shot.saved, shot.name) == (True, "Sonntag Brasil")
    assert shot.note == "8 s  Preinfusion\nKaffee gewogen"
    barista.async_update_shot(1, name="", note=" ")
    assert (shot := barista.shots[0]).saved and (shot.name, shot.note) == (None, None)
    with pytest.raises(KeyError):
        barista.async_update_shot(99, saved=True)


def test_saved_shots_stay(barista: Barista) -> None:
    """Gespeichert heißt: Er verschwindet nie von selbst und nimmt den übrigen keinen Platz weg."""
    brew(barista, COARSE)
    brew(barista, COARSE)
    barista.async_update_shot(1, saved=True)
    for _ in range(150):
        brew(barista, FITS)
    assert barista.shots[0].id == 1
    assert len(barista.shots) == 101


def test_repeat_a_shot(barista: Barista) -> None:
    barista.async_new_beans("Brasil")
    barista.async_set_grind(11.5)
    brew(barista, pump_run(7, temp=94))
    barista.async_new_beans("Kenia")
    barista.async_set_grind(9)
    brew(barista, FITS)
    barista.async_repeat(1)
    assert (barista.current.name, barista.grind) == ("Brasil", 11.5)
    assert barista.repeating == barista.shot(1)
    assert barista.headline("de") == "Wiederholen: Mahlgrad 11,5 · 94 °C · 1:2"
    text = barista.text("de")
    assert text == (
        "Du wiederholst einen Bezug mit Brasil: Mahlgrad 11,5, 18 Gramm Kaffee, 94 Grad und "
        "36 Gramm in der Tasse, also 1 zu 2. "
        "Temperatur und Menge stellst du in der Roxy-App ein."
    )
    barista.async_update_shot(1, name="Sonntag")
    assert barista.text("de").startswith("Du wiederholst „Sonntag“ mit Brasil: ")
    assert barista.text("en").startswith("You are repeating “Sonntag” with Brasil: ")
    brew(barista, pump_run(7, temp=94))
    assert barista.repeating is None
    assert barista.headline("de") == "Mahlgrad passt"


def test_repeating_ends_with_other_plans(barista: Barista) -> None:
    brew(barista, FITS)
    for change in (
        lambda: barista.async_repeat(None),
        lambda: barista.async_new_beans("Kenia"),
        lambda: barista.async_select_beans(1),
        lambda: barista.async_new_grinder("Niche"),
        lambda: barista.async_select_grinder(1),
    ):
        barista.async_repeat(1)
        assert barista.repeating is not None
        change()
        assert barista.repeating is None
    barista.async_repeat(1)
    barista.async_delete_shot(1)
    assert barista.repeating is None
    with pytest.raises(KeyError):
        barista.async_repeat(1)


# ---------------------------------------------------------------------- Mühlen


def test_one_grinder_needs_no_name(barista: Barista) -> None:
    """Wer nur eine Mühle hat, merkt von den Mühlen nichts."""
    assert barista.grinder_name(barista.grinder, "de") == "Mühle 1"
    assert barista.grinder_name(barista.grinder, "en") == "Grinder 1"
    barista.async_set_grind(11)
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    barista.async_new_beans("Kenia")
    barista.async_select_beans(1)
    assert barista.shots[0].grinder == 1
    assert "Mühle" not in barista.text("de")


def test_each_grinder_has_its_own_settings(barista: Barista) -> None:
    barista.async_new_beans("Brasil")
    barista.async_set_grind(11)
    niche = barista.async_new_grinder("Niche", grind_step=0.5, finer_is_smaller=False)
    assert (barista.grinder, barista.grind) == (niche, None)
    barista.async_set_grind(42)
    brew(barista, COARSE)
    rate(barista, Taste.SOUR)
    assert barista.shots[0].grinder == niche.id
    # Größere Zahlen mahlen feiner, in halben Schritten.
    change = barista.advice.primary
    assert (change.lever, change.before, change.after) == (Lever.FINER, 42, 42.5)
    barista.async_select_grinder(1)
    assert barista.grind == 11
    barista.async_new_beans("Kenia")
    assert barista.grind == 11  # die Mühle steht noch so
    barista.async_select_grinder(niche.id)
    assert barista.grind == 42


def test_beans_bring_back_their_grinder(barista: Barista) -> None:
    barista.async_new_beans("Brasil")
    brew(barista, FITS)
    niche = barista.async_new_grinder("Niche")
    barista.async_new_beans("Entkoffeiniert")
    brew(barista, FITS)
    barista.async_select_beans(1)
    assert barista.grinder.id == 1
    barista.async_select_beans(2)
    assert barista.grinder.id == niche.id


def test_another_grinder_starts_over(barista: Barista) -> None:
    """Zahlen und Druck der einen Mühle sagen nichts über die andere."""
    barista.async_new_beans("Brasil")
    barista.async_set_grind(11)
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    barista.async_new_grinder("Niche")
    assert barista.headline("de") == "Noch kein Bezug mit dieser Mühle"
    assert barista.text("de") == "Zu Brasil aus der Mühle Niche kenne ich noch keinen Bezug."
    assert barista.text("en") == "I have not seen a shot with Brasil from the grinder Niche yet."
    barista.async_set_grind(20)
    brew(barista, COARSE)
    rate(barista, Taste.SOUR)
    assert barista.advice.last_good is None
    assert barista.headline("de") == "Feiner mahlen: 20 → 19"
    barista.async_select_grinder(1)
    assert barista.text("de") == (
        "Dein letzter guter Bezug mit Brasil lief mit Mahlgrad 11 an Mühle 1, 92 Grad und "
        "einem Brühverhältnis von 1 zu 2. Stell alles wieder so ein."
    )
    assert barista.answer("de").startswith(
        "Der letzte Bezug lief noch mit Brasil aus der Mühle Niche."
    )


def test_failures_on_another_grinder_do_not_count(barista: Barista) -> None:
    """Was mit der einen Mühle nicht half, spricht bei der anderen nicht gegen die Bohnen."""
    barista.async_new_beans("Brasil")
    for _ in range(4):
        brew(barista, FITS)
        rate(barista, Taste.SOUR)
    barista.async_new_grinder("Niche")
    assert barista.history == []
    brew(barista, FITS)
    rate(barista, Taste.SOUR)
    assert barista.advice.primary.lever is Lever.MORE_YIELD
    assert barista.history == []
    barista.async_select_grinder(1)
    assert len(barista.history) == 4


def test_grinders_are_managed_like_beans(barista: Barista) -> None:
    barista.async_update_grinder(1, name="Eureka", grind_step=0.25)
    assert (barista.grinder.name, barista.setup.grind_step) == ("Eureka", 0.25)
    barista.async_new_grinder("Niche")
    with pytest.raises(NameTaken):
        barista.async_update_grinder(2, name="eureka")
    assert barista.async_new_grinder("eureka").id == 1  # die gibt es schon
    assert (barista.grinder.id, len(barista.grinders)) == (1, 2)
    with pytest.raises(KeyError):
        barista.async_select_grinder(99)


def test_unnamed_grinders_never_share_a_name(barista: Barista) -> None:
    barista.async_update_grinder(1, name="Mühle 2")
    assert barista.grinder_name(barista.async_new_grinder(), "de") == "Mühle 3"


def test_rating_the_last_shot_asks_for_advice(barista: Barista) -> None:
    """Wer den letzten Bezug bewertet, will den Rat dazu und nicht mehr wiederholen."""
    brew(barista, FITS)
    brew(barista, FITS)
    barista.async_repeat(1)
    barista.async_rate(Taste.GOOD, shot_id=1)
    assert barista.repeating is not None
    barista.async_rate(Taste.SOUR)
    assert barista.headline("de") == "Brühverhältnis 1:2 → 1:2,2"


def test_deleting_a_grinder_keeps_its_shots(barista: Barista) -> None:
    barista.async_new_beans("Brasil")
    barista.async_set_grind(11)
    brew(barista, FITS)
    barista.async_new_grinder("Niche")
    barista.async_set_grind(20)
    barista.async_delete_grinder(1)
    assert [grinder.name for grinder in barista.grinders] == ["Niche"]
    assert (barista.shots[0].grinder, barista.shots[0].grind) == (None, 11)
    barista.async_repeat(1)
    assert (barista.grinder.name, barista.grind) == ("Niche", 20)  # 11 gehörte zur alten
    assert "Mahlgrad" not in barista.headline("de")
    barista.async_delete_grinder(2)
    assert [barista.grinder_name(g, "de") for g in barista.grinders] == ["Mühle 1"]


def test_shot_can_be_moved_to_another_grinder(barista: Barista) -> None:
    brew(barista, FITS)
    barista.async_new_grinder("Niche")
    barista.async_update_shot(1, grinder=2)
    assert barista.shots[0].grinder == 2
    with pytest.raises(KeyError):
        barista.async_update_shot(1, grinder=99)


# ---------------------------------------------------------------------- Berichtigen


def test_correcting_the_last_shot_corrects_what_is_in_the_grinder(barista: Barista) -> None:
    """Lief der letzte Bezug schon mit anderen Bohnen, sind sie auch jetzt in der Mühle."""
    barista.async_new_beans("Kenia")
    barista.async_new_beans("Brasil")
    barista.async_set_grind(11)
    brew(barista, FITS)
    barista.async_set_grind(10)
    barista.async_update_shot(1, beans=1)
    assert (barista.shots[0].beans, barista.shots[0].grind) == (1, 11)
    assert (barista.current.name, barista.grind) == ("Kenia", 10)  # so steht die Mühle
    niche = barista.async_new_grinder("Niche")
    barista.async_select_grinder(1)
    barista.async_update_shot(1, grinder=niche.id, grind=20)
    assert (barista.grinder, barista.grind) == (barista.grinders[1], 20)
    assert barista.shots[0].grind == 20


def test_correcting_the_grind_of_the_last_shot(barista: Barista) -> None:
    barista.async_set_grind(11)
    brew(barista, FITS)
    barista.async_update_shot(1, grind=12)
    assert (barista.shots[0].grind, barista.grind) == (12, 12)
    barista.async_set_grind(10)
    barista.async_update_shot(1, grind=13)
    assert (barista.shots[0].grind, barista.grind) == (13, 10)  # seither verstellt
    barista.async_update_shot(1, grind=None)
    assert (barista.shots[0].grind, barista.grind) == (None, 10)


def test_correcting_an_earlier_shot_changes_nothing_else(barista: Barista) -> None:
    barista.async_new_beans("Kenia")
    barista.async_set_grind(9)
    brew(barista, FITS)
    barista.async_new_beans("Brasil")
    barista.async_set_grind(11)
    barista.async_update_shot(1, beans=2, grind=10)  # gehört zu den neuen Bohnen
    assert (barista.shots[0].beans, barista.current.name, barista.grind) == (2, "Brasil", 11)
    brew(barista, FITS)
    barista.async_update_shot(1, beans=1)
    assert (barista.current.name, barista.grind) == ("Brasil", 11)
    with pytest.raises(KeyError):
        barista.async_update_shot(1, beans=99)


def test_new_beans_leave_saved_shots_alone(barista: Barista) -> None:
    barista.async_new_beans("Kenia")
    brew(barista, FITS)
    barista.async_update_shot(1, saved=True, name="Sonntag")
    barista.async_new_beans("Brasil")
    brew(barista, FITS)
    assert [(shot.beans, shot.saved, shot.name) for shot in barista.shots] == [
        (1, True, "Sonntag"), (2, False, None),
    ]


# ---------------------------------------------------------------------- Neustart


async def test_everything_survives_a_restart(
    hass: HomeAssistant, entry: MockConfigEntry, barista: Barista
) -> None:
    barista.async_set_grind(11)
    brew(barista, FITS)
    barista.async_update_shot(1, saved=True, name="Sonntag", note="langsam")
    barista.async_new_grinder("Niche", grind_step=0.5, finer_is_smaller=False)
    barista.async_set_grind(40)
    brew(barista, FITS)
    barista.async_repeat(1)
    after = await _restarted(hass, entry, barista)
    assert after.shots == barista.shots
    assert (after.beans, after.grinders) == (barista.beans, barista.grinders)
    assert (after.grinder, after.grind) == (barista.grinder, 11)
    assert after.repeating == barista.repeating is not None


async def test_takes_over_the_data_of_older_versions(
    hass: HomeAssistant, hass_storage: dict[str, Any], entry: MockConfigEntry, barista: Barista
) -> None:
    """So sah der Speicher bis 0.3.1 aus. Verlauf und Mahlgrad dürfen nicht verloren gehen."""
    brew(barista, FITS)
    old_shot = barista.as_dict()["shots"][0]
    for key in ("grinder", "saved", "name", "note", "room"):
        del old_shot[key]
    key = f"roxy.{entry.entry_id}"
    hass_storage[key] = {
        "version": 1, "minor_version": 1, "key": key,
        "data": {
            "beans": [
                {"id": 1, "name": "Brasil", "roast": "dark", "grind": 11},
                {"id": 2, "name": None, "roast": None, "grind": None},
            ],
            "current": 1, "grind": 12, "next_shot": 2,
            "shots": [{**old_shot, "grind": 11, "taste": "good"}],
        },
    }
    after = Barista(hass, entry)
    await after.async_load()
    assert (after.grind, after.shots[0].grind, after.shots[0].grinder) == (11, 11, 1)
    assert isinstance(after.shots[0].at, datetime)
    after.async_select_beans(2)
    assert after.grind == 11  # so steht die Mühle
    after.async_select_beans(1)
    assert after.headline("de") == "So lassen"


def test_profiles_have_independent_recipes_and_references(barista: Barista) -> None:
    barista.async_new_beans("Brasil")
    barista.async_set_profile(1, "Espresso", 18, profile=1)
    barista.async_set_grind(11)
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    barista.async_set_profile(1, "Café Crème", 15)
    assert barista.history == []
    assert barista.good_shot(1) is None
    assert "Café Crème" in barista.recall("de")
    barista.async_set_grind(16)
    brew(barista, COARSE)
    assert barista.advice.last_good is None
    rate(barista, Taste.GOOD)
    assert barista.good_shot(1).id == 2
    barista.async_set_profile(1, "Ristretto", 17.5)
    brew(barista, FITS)
    barista.async_select_beans(1, profile=1)
    assert (barista.grind, barista.setup.dose_g) == (11, 18)
    assert barista.good_shot(1).id == 1
    assert len(barista.history) == 1
    barista.async_repeat(2)
    assert (barista.profile.name, barista.grind, barista.setup.dose_g) == ("Café Crème", 16, 15)
    assert "Café Crème" in barista.text("de")
    barista.async_set_profile(1, "Crème", 16, profile=2)
    assert barista.brew(barista.shot(2)).setup.dose_g == 15
    assert barista.shot(3).dose_g == 17.5
    barista.async_new_beans("Kenia")
    barista.async_select_beans(1)
    assert (barista.profile.name, barista.grind) == ("Crème", 16)


def test_profile_grinders_and_history_survive_trimming(barista: Barista) -> None:
    barista.async_set_grind(10)
    brew(barista, FITS)
    rate(barista, Taste.GOOD)
    brew(barista, FITS)
    barista.async_set_profile(1, "Crème", None)
    grinder = barista.async_new_grinder("Niche")
    barista.async_set_grind(30)
    for _ in range(110):
        brew(barista, COARSE)
    assert barista.shot(1).taste == Taste.GOOD
    assert barista.shot(2).profile == 1
    barista.async_select_beans(1, 1)
    assert (barista.grinder.id, barista.grind) == (1, 10)
    barista.async_select_beans(1, 2)
    assert (barista.grinder.id, barista.grind) == (grinder.id, 30)
    barista.async_delete_grinder(grinder.id)
    assert not barista.profile.grinds


def test_only_empty_profiles_can_be_removed(barista: Barista) -> None:
    brew(barista, FITS)
    barista.async_set_profile(1, " Filter ", 15)
    with pytest.raises(NameTaken):
        barista.async_set_profile(1, "FILTER", None)
    with pytest.raises(KeyError):
        barista.async_delete_profile(1, 1)
    with pytest.raises(KeyError):
        barista.async_update_shot(1, profile=9)
    assert barista.shot(1).profile == 1
    barista.async_delete_profile(1, 2)
    assert barista.profile.id == 1 and not barista.prepared
    assert len(barista.current.profiles) == 1


async def test_migrates_existing_grinds_and_keeps_pending_shots(
    hass: HomeAssistant, hass_storage: dict[str, Any], entry: MockConfigEntry, barista: Barista
) -> None:
    barista.async_set_grind(11)
    brew(barista, FITS)
    barista.async_update_shot(1, saved=True, note="alt")
    old = barista.as_dict()
    old.pop("prepared")
    old["beans"][0] = dict(id=1, name="Brasil", roast=None, grinds={"1": 11})
    for key in ("profile", "confirmed"):
        old["shots"][0].pop(key)
    key = f"roxy.{entry.entry_id}"
    hass_storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": old}
    barista = Barista(hass, entry)
    await barista.async_load()
    assert barista.shot(1).confirmed and barista.shot(1).note == "alt"
    assert barista.grind == 11 and not barista.prepared
    barista.async_set_profile(1, "Crème", 15)
    barista.async_set_grind(22)
    brew(barista, COARSE)
    brew(barista, FITS)
    after = await _restarted(hass, entry, barista)
    assert [s.confirmed for s in after.shots] == [True, True, False]
    assert (after.profile.id, after.grind) == (2, 22)
    after.async_assign_shot(3, 1, 1)
    assert after.shot(3).confirmed and after.shot(3).grind == 11
    assert after.shot(1).saved


def test_moving_a_shot_does_not_replace_a_known_grind(barista: Barista) -> None:
    barista.async_set_grind(11)
    brew(barista, FITS)
    barista.async_set_profile(1, "Crème", 15)
    barista.async_set_grind(16)
    brew(barista, FITS)
    barista.async_update_shot(2, profile=1)
    assert barista.shot(2).grind == 16  # so gemahlen
    assert (barista.profile.id, barista.grind) == (1, 11)  # so im Zielprofil gemerkt
    barista.async_select_beans(1, 2)
    assert barista.grind == 16
