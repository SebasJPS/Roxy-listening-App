"""Regelwerk des Barista: vom Geschmack zum Vorschlag."""

from __future__ import annotations

from itertools import product

import pytest

from custom_components.roxy.advice import (
    WINDOWS,
    Brew,
    Change,
    Grind,
    Lever,
    Rating,
    Reason,
    Roast,
    Setup,
    Strength,
    Taste,
    advise,
    check,
)
from custom_components.roxy.analysis import Control, ShotMetrics, analyse

from .common import REPLAY, play

COMPLAINTS = [taste for taste in Taste if taste is not Taste.GOOD]


def brew(
    pressure: float = 7.0,
    ratio: float = 2.0,
    *,
    control: Control = Control.FLOW,
    flow: float = 1.6,
    temp: float = 92.0,
    brew_temp: float | None = None,
    drop: float = 0.3,
    weight: float | None = None,
    complete: bool = True,
    pressure_target: float | None = None,
    grind: float | None = None,
    setup: Setup = Setup(),
) -> Brew:
    target = ratio * setup.dose_g
    metrics = ShotMetrics(
        duration_s=26,
        weight_g=target - 1 if weight is None else weight,
        target_weight_g=target,
        target_temp_c=temp,
        brew_temp_c=temp - 0.5 if brew_temp is None else brew_temp,
        pressure_bar=pressure,
        pressure_target_bar=pressure_target or (9 if control is Control.PRESSURE else 10),
        flow_ml_s=flow,
        flow_target_ml_s=5 if control is Control.PRESSURE else 1.6,
        pressure_drop_bar=drop,
        control=control,
        complete=complete,
    )
    return Brew(metrics, setup, grind)


def fast(ratio: float = 2.0) -> Brew:
    """Klassisch 9 bar, zu grob gemahlen."""
    return brew(9, ratio, control=Control.PRESSURE, flow=3.4)


def slow(ratio: float = 2.0) -> Brew:
    """Klassisch 9 bar, zu fein gemahlen."""
    return brew(9, ratio, control=Control.PRESSURE, flow=0.8)


def levers(advice) -> tuple[Lever, Lever | None]:
    return advice.primary.lever, advice.alternative and advice.alternative.lever


# ---------------------------------------------------------------------- der aufgezeichnete Bezug


def test_recorded_shot_too_sour():
    """6,4 bar passen, aber 30,5 g aus 18 g sind kurz: mehr Wasser holt die Süße heraus."""
    advice = advise(Taste.SOUR, Brew(analyse(play(REPLAY)), Setup()))
    assert advice.primary == Change(Lever.MORE_YIELD, 30.5, pytest.approx(34.2))
    assert advice.alternative == Change(Lever.HOTTER, 92, 94)
    assert advice.reason is Reason.GRIND


def test_recorded_shot_too_burnt():
    advice = advise(Taste.BURNT, Brew(analyse(play(REPLAY)), Setup()))
    assert advice.primary == Change(Lever.COOLER, 92, 89)
    assert advice.reason is Reason.BURNT


# ---------------------------------------------------------------------- Mahlgrad erkennen


@pytest.mark.parametrize(
    ("shot", "grind"),
    [
        (brew(4.2), Grind.TOO_COARSE),
        (brew(5.5), Grind.SOFT),
        (brew(6.4), Grind.FITS),
        (brew(9.0), Grind.FITS),
        (brew(9.6), Grind.TOO_FINE),
        (brew(9.9, control=Control.LIMIT, flow=0.8), Grind.TOO_FINE),
        # Beim Druckprofil sagt der Druck nichts, dafür der Fluss.
        (fast(), Grind.TOO_COARSE),
        (brew(9, control=Control.PRESSURE, flow=1.8), Grind.FITS),
        (brew(6, control=Control.PRESSURE, flow=1.8), Grind.FITS),
        (slow(), Grind.TOO_FINE),
        # Helle Röstungen brauchen weniger Druck.
        (brew(4.5, setup=Setup(roast=Roast.LIGHT)), Grind.SOFT),
        (brew(5.5, setup=Setup(roast=Roast.LIGHT)), Grind.FITS),
        (brew(9, control=Control.PRESSURE, flow=2.8, setup=Setup(roast=Roast.LIGHT)), Grind.FITS),
    ],
)
def test_grind(shot, grind):
    assert shot.grind_verdict is grind


# ---------------------------------------------------------------------- Regeln


@pytest.mark.parametrize(
    ("taste", "shot", "expected"),
    [
        (Taste.SOUR, brew(4.2), (Lever.FINER, Lever.MORE_YIELD)),
        (Taste.SOUR, fast(), (Lever.FINER, Lever.MORE_COFFEE)),
        (Taste.SOUR, brew(5.5), (Lever.FINER, Lever.MORE_YIELD)),
        (Taste.SOUR, brew(7), (Lever.MORE_YIELD, Lever.HOTTER)),
        (Taste.SOUR, brew(7, 2.7), (Lever.FINER, Lever.HOTTER)),
        (Taste.SOUR, brew(8.8, 2.7), (Lever.HOTTER, Lever.PUCK)),
        (Taste.SOUR, brew(9.6), (Lever.COARSER, Lever.MORE_YIELD)),
        (Taste.SOUR, slow(), (Lever.COARSER, Lever.MORE_YIELD)),
        (Taste.BITTER, brew(9.6), (Lever.COARSER, Lever.COOLER)),
        (Taste.BITTER, slow(), (Lever.COARSER, Lever.LESS_YIELD)),
        (Taste.BITTER, brew(7, 2.7), (Lever.LESS_YIELD, Lever.COOLER)),
        (Taste.BITTER, brew(7), (Lever.COOLER, Lever.COARSER)),
        (Taste.BITTER, brew(8.5), (Lever.COARSER, Lever.COOLER)),
        (Taste.BITTER, brew(4.2), (Lever.COOLER, Lever.CLEAN)),
        (Taste.BITTER, fast(), (Lever.PUCK, Lever.COOLER)),
        (Taste.BURNT, brew(9.6), (Lever.COARSER, Lever.COOLER)),
        (Taste.BURNT, brew(7), (Lever.COOLER, Lever.LESS_YIELD)),
        (Taste.BURNT, brew(7, temp=90), (Lever.LESS_YIELD, Lever.COOLER)),
        (Taste.BURNT, brew(7, 1.6, temp=88), (Lever.CLEAN, Lever.BEANS)),
        (Taste.WATERY, fast(), (Lever.FINER, Lever.MORE_COFFEE)),
        (Taste.WATERY, brew(4.2, 2.4), (Lever.FINER, Lever.LESS_YIELD)),
        (Taste.WATERY, brew(9.6), (Lever.COARSER, Lever.PUCK)),
        (Taste.WATERY, brew(7, 2.4), (Lever.LESS_YIELD, Lever.MORE_COFFEE)),
        (Taste.WATERY, brew(5.5, 1.7), (Lever.FINER, Lever.MORE_COFFEE)),
        (Taste.WATERY, brew(7, 1.7), (Lever.WEIGH, Lever.MORE_COFFEE)),
        (Taste.STRONG, brew(7), (Lever.MORE_YIELD, Lever.DILUTE)),
        (Taste.STRONG, brew(7, 2.7), (Lever.LESS_COFFEE, Lever.DILUTE)),
        (Taste.SALTY, brew(4.2), (Lever.FINER, Lever.MORE_YIELD)),
        (Taste.SALTY, brew(5.5), (Lever.FINER, Lever.MORE_YIELD)),
        (Taste.SALTY, brew(7), (Lever.MORE_YIELD, Lever.HOTTER)),
        (Taste.SALTY, brew(7, 2.7), (Lever.WATER, Lever.HOTTER)),
        (Taste.DRY, brew(9.6), (Lever.COARSER, Lever.PUCK)),
        (Taste.DRY, brew(7, drop=1.6), (Lever.COARSER, Lever.PUCK)),
        (Taste.DRY, brew(7, 2.7), (Lever.LESS_YIELD, Lever.COARSER)),
        (Taste.DRY, brew(7), (Lever.COARSER, Lever.PUCK)),
        (Taste.FLAT, brew(5.5), (Lever.FINER, Lever.MORE_COFFEE)),
        (Taste.FLAT, brew(7), (Lever.BEANS, Lever.HOTTER)),
        # Sauer und dünn: Mehr Wasser machte ihn noch dünner, weniger noch saurer.
        (Taste.SOUR_AND_WATERY, brew(4.2), (Lever.FINER, Lever.HOTTER)),
        (Taste.SOUR_AND_WATERY, brew(7), (Lever.FINER, Lever.HOTTER)),
        (Taste.SOUR_AND_WATERY, brew(8.8), (Lever.HOTTER, Lever.MORE_COFFEE)),
        (Taste.SOUR_AND_WATERY, brew(9.6), (Lever.COARSER, Lever.PUCK)),
        (Taste.SOUR_AND_WATERY, fast(), (Lever.FINER, Lever.HOTTER)),
        (Taste.SOUR_AND_BITTER, brew(9.6), (Lever.COARSER, Lever.PUCK)),
        (Taste.SOUR_AND_BITTER, brew(7, 1.6), (Lever.MORE_YIELD, Lever.PUCK)),
        (Taste.SOUR_AND_BITTER, brew(7), (Lever.PUCK, Lever.COARSER)),
    ],
)
def test_rules(taste, shot, expected):
    assert levers(advise(taste, shot)) == expected


def test_thin_from_one_to_one_point_nine():
    """34,2 g aus 18 g sind genau 1:1,9, auch wenn sich der Rechner um 0,0000001 vertut."""
    dark = Setup(roast=Roast.DARK)
    assert advise(Taste.WATERY, brew(7, 1.9, setup=dark)).primary.lever is Lever.LESS_YIELD


@pytest.mark.parametrize("taste", [Taste.SOUR, Taste.SOUR_AND_WATERY])
def test_cold_water_comes_before_the_recipe(taste):
    """Zu früh gestartet: Dann ist das Rezept nicht schuld."""
    advice = advise(taste, brew(4.2, brew_temp=89.5))
    assert levers(advice) == (Lever.FLUSH, None)
    assert advice.reason is Reason.COLD


def test_shot_stopped_early():
    """Von Hand beendet: Mehr Zielgewicht hülfe nicht, wenn es gar nicht erreicht wurde."""
    for taste in (Taste.SOUR, Taste.SALTY, Taste.STRONG, Taste.SOUR_AND_BITTER):
        assert advise(taste, brew(7, 2.0, weight=22)).primary.lever is Lever.FULL_SHOT
    # Für alle anderen Regeln zählt dann, was in der Tasse gelandet ist.
    assert advise(Taste.WATERY, brew(7, 2.4, weight=26)).primary.lever is Lever.WEIGH


def test_choked_shot_is_not_blamed_on_stopping_early():
    """Verstopft und deshalb abgebrochen: Schuld ist der Mahlgrad."""
    choked = brew(9.9, control=Control.LIMIT, flow=0.5, weight=2)
    for taste in (Taste.SOUR, Taste.SALTY, Taste.STRONG):
        assert levers(advise(taste, choked)) == (Lever.COARSER, Lever.FULL_SHOT)


def test_yield_of_a_shot_stopped_early_starts_from_the_setting():
    """In der App steht das Zielgewicht und nicht, was davon in der Tasse gelandet ist."""
    change = advise(Taste.BITTER, brew(7, 3.0, weight=45)).primary
    assert change == Change(Lever.LESS_YIELD, 54, pytest.approx(39.6))


def test_far_too_short_needs_more_than_a_step():
    """1:0,6 auf 1:0,8 wäre immer noch kein Espresso."""
    assert advise(Taste.SOUR, brew(7, 0.6, weight=10.8)).primary.after == 18


def test_almost_empty_cup():
    """Ohne Zielgewicht von Hand beendet: „von 1 zu 0 auf 1 zu 1“ hülfe niemandem."""
    assert advise(Taste.SOUR, brew(7, 0.1, weight=1.8)).primary.lever is Lever.FULL_SHOT
    choked = brew(9.9, 0.1, control=Control.LIMIT, flow=0.5, weight=1.8)
    assert levers(advise(Taste.STRONG, choked)) == (Lever.COARSER, Lever.FULL_SHOT)


def test_good_changes_nothing():
    advice = advise(Taste.GOOD, brew(4.2))
    assert (advice.primary, advice.alternative) == (None, None)


# ---------------------------------------------------------------------- ohne brauchbare Daten


@pytest.mark.parametrize("taste", COMPLAINTS)
@pytest.mark.parametrize(
    ("shot", "reason"),
    [
        (None, Reason.NO_SHOT),
        (brew(complete=False), Reason.INCOMPLETE),
        (brew(4, 9.0), Reason.NOT_ESPRESSO),  # Café Crème
    ],
)
def test_general_tip_without_usable_data(taste, shot, reason):
    advice = advise(taste, shot)
    assert advice.reason is reason
    assert advice.primary is not None
    assert advice.primary.before is None  # keine Zahlen, die sich nicht belegen lassen


# ---------------------------------------------------------------------- Schrittweite


@pytest.mark.parametrize(
    ("strength", "yield_g", "temp"),
    [(Strength.MILD, 37.8, 91), (Strength.NORMAL, 39.6, 90), (Strength.STRONG, 43.2, 89)],
)
def test_strength_sets_the_step(strength, yield_g, temp):
    assert advise(Taste.SOUR, brew(7), strength).primary.after == pytest.approx(yield_g)
    assert advise(Taste.BITTER, brew(7), strength).primary.after == temp


def test_short_shots_get_a_noticeable_step():
    """12 % mehr als 1:1,2 wären keine 3 g."""
    assert advise(Taste.SOUR, brew(7, 1.2)).primary.after == pytest.approx(1.4 * 18)


def test_no_step_that_disappears_in_the_noise():
    """Die Maschine schwankt selbst um 1 °C: Reicht der Platz nicht für mehr, hilft etwas anderes."""
    assert advise(Taste.SOUR, brew(8.8, 2.7, temp=94)).primary.lever is Lever.PUCK
    light = Setup(roast=Roast.LIGHT)
    assert advise(Taste.BURNT, brew(7, 1.6, setup=light)).primary.lever is Lever.CLEAN


def test_slightly_low_pressure_needs_a_small_step():
    change = advise(Taste.WATERY, brew(5.5, 1.7)).primary
    assert change == Change(Lever.FINER, size=Strength.MILD)


@pytest.mark.parametrize(
    ("strength", "smaller_is_finer", "after"),
    [
        (Strength.MILD, True, 11.5),
        (Strength.NORMAL, True, 11),
        (Strength.STRONG, True, 10),
        (Strength.NORMAL, False, 13),
    ],
)
def test_grind_setting(strength, smaller_is_finer, after):
    setup = Setup(finer_is_smaller=smaller_is_finer)
    change = advise(Taste.SOUR, brew(4.2, grind=12, setup=setup), strength).primary
    assert (change.lever, change.before, change.after) == (Lever.FINER, 12, after)


@pytest.mark.parametrize(
    ("shot", "change"),
    [
        (brew(3.2), Change(Lever.FINER, size=Strength.STRONG)),
        (brew(3.2, setup=Setup(roast=Roast.LIGHT)), Change(Lever.FINER)),
        (brew(9, control=Control.PRESSURE, flow=4.5), Change(Lever.FINER, size=Strength.STRONG)),
        (brew(10, control=Control.LIMIT, flow=0.5), Change(Lever.COARSER, size=Strength.STRONG)),
    ],
)
def test_far_off_takes_a_bigger_step(shot, change):
    assert advise(Taste.SOUR, shot).primary == change


def test_grind_setting_changes_visibly():
    """Ein halber Schritt von 0,01 wäre gerundet gar keiner: „5 statt 5“."""
    shot = brew(5.5, 1.7, grind=5, setup=Setup(finer_is_smaller=False, grind_step=0.01))
    assert advise(Taste.WATERY, shot).primary.lever is Lever.MORE_COFFEE


def test_grind_setting_is_optional():
    change = advise(Taste.SOUR, brew(4.2)).primary
    assert change == Change(Lever.FINER, size=Strength.NORMAL)


# ---------------------------------------------------------------------- Grenzen


def test_never_leaves_the_safe_range():
    """Kein Vorschlag führt aus dem Bereich, in dem Espresso gelingt."""
    combinations = product(
        COMPLAINTS,
        (3.5, 5, 5.6, 6.4, 7.9, 8.5, 9, 9.6),
        Control,
        (0.7, 1.6, 3.0),
        (1.2, 1.6, 2.0, 2.4, 2.9, 3.3),
        (None, *Roast),
        (84, 88, 90, 92, 95, 97),
        Strength,
    )
    for taste, pressure, control, flow, ratio, roast, temp, strength in combinations:
        setup = Setup(roast=roast)
        shot = brew(pressure, ratio, control=control, flow=flow, temp=temp, setup=setup)
        advice = advise(taste, shot, strength)
        window = WINDOWS[roast]
        changes = [c for c in (advice.primary, advice.alternative) if c is not None]
        assert changes, shot
        assert len({c.lever.group for c in changes}) == len(changes), advice
        for change in changes:
            if change.lever is Lever.HOTTER:
                assert temp < change.after <= window.temp[1], (shot, change)
            if change.lever is Lever.COOLER:
                assert window.temp[0] <= change.after < temp, (shot, change)
            if change.lever is Lever.MORE_YIELD:
                assert ratio < change.after / setup.dose_g <= window.ratio[1] + 0.05
            if change.lever is Lever.LESS_YIELD:
                assert window.ratio[0] - 0.05 <= change.after / setup.dose_g < ratio
            if change.lever is Lever.FINER:
                assert shot.grind_verdict is not Grind.TOO_FINE, (taste, shot)
            if change.lever is Lever.COARSER:
                assert shot.grind_verdict is not Grind.TOO_COARSE, (taste, shot)


# ---------------------------------------------------------------------- Gedächtnis


def rated(taste: Taste, shot: Brew) -> Rating:
    return Rating(taste, shot, advise(taste, shot).primary)


def test_opposite_complaint_meets_in_the_middle():
    """Bei 94 °C bitter, bei 90 °C sauer: 92 °C liegen dazwischen."""
    history = [rated(Taste.BITTER, brew(8.8, 2.7, temp=94, setup=Setup()))]
    # Bei 1:2,7 rät die Regel zu weniger Menge; für die Temperatur zählt nur ein Rat zur Temperatur.
    assert history[0].change.lever is Lever.LESS_YIELD

    history = [rated(Taste.BITTER, brew(7, temp=94))]
    assert history[0].change == Change(Lever.COOLER, 94, 92)
    advice = advise(Taste.SOUR, brew(8.8, 2.7, temp=92), history=history)
    assert advice.primary == Change(Lever.HOTTER, 92, 93)


def test_exhausted_lever_gives_way_to_the_next():
    """Bei 93 °C bitter, bei 92 °C sauer: An der Temperatur liegt es nicht."""
    history = [rated(Taste.BITTER, brew(7, temp=93))]
    advice = advise(Taste.SOUR, brew(8.8, 2.7, temp=92), history=history)
    assert Lever.HOTTER not in levers(advice)


def test_grind_goes_half_a_step_back():
    """Feiner gemahlen und jetzt zu bitter: Der richtige Mahlgrad liegt dazwischen."""
    history = [rated(Taste.SOUR, brew(4.2, grind=12))]
    change = advise(Taste.BITTER, brew(9.6, grind=11), history=history).primary
    assert change == Change(Lever.COARSER, 11, 11.5, Strength.MILD)

    history = [rated(Taste.SOUR, brew(4.2))]  # ohne Zahlen von der Mühle
    change = advise(Taste.BITTER, brew(9.6), history=history).primary
    assert change == Change(Lever.COARSER, size=Strength.MILD)


def test_checks_are_not_repeated():
    """Wer schon gereinigt hat, soll nicht beim nächsten Bezug wieder reinigen."""
    shot = brew(7, 1.6, temp=88)
    history = [rated(Taste.BURNT, shot)]
    assert history[0].change.lever is Lever.CLEAN
    assert advise(Taste.BURNT, shot, history=history).primary.lever is Lever.BEANS


def test_after_two_steps_the_next_lever():
    """Zweimal mehr Wasser hat nicht geholfen: Dann ist die Temperatur dran."""
    history = [rated(Taste.SOUR, brew(7, 1.7))]
    assert advise(Taste.SOUR, brew(7, 1.9), history=history).primary.lever is Lever.MORE_YIELD
    history.append(rated(Taste.SOUR, brew(7, 1.9)))
    assert advise(Taste.SOUR, brew(7, 2.1), history=history).primary.lever is Lever.HOTTER


def test_less_water_is_left_when_cooler_and_coarser_did_not_help():
    """Bitter und schon so kühl und grob, wie es geht: Dann hilft ein kürzerer Bezug."""
    advice = advise(Taste.BITTER, brew(5.2, temp=88))
    assert levers(advice) == (Lever.LESS_YIELD, Lever.CLEAN)


def test_advice_that_was_not_followed_stays():
    history = [rated(Taste.SOUR, brew(7, 1.7))] * 2
    assert advise(Taste.SOUR, brew(7, 1.7), history=history).primary.lever is Lever.MORE_YIELD


def test_success_in_between_starts_over():
    history = [
        rated(Taste.SOUR, brew(7, 1.7)),
        rated(Taste.SOUR, brew(7, 1.9)),
        Rating(Taste.GOOD, brew(7, 2.1), None),
        rated(Taste.SOUR, brew(7, 2.1)),
    ]
    assert advise(Taste.SOUR, brew(7, 2.1), history=history).primary.lever is Lever.MORE_YIELD


@pytest.mark.parametrize("grinds", [(None, None, None), (13, 12, 11)])
def test_far_too_coarse_stays_first(grinds):
    """Solange der Druck klar zu niedrig ist, geht es weiter feiner."""
    shots = [brew(p, grind=g) for p, g in zip((3.6, 4.1, 4.6), grinds, strict=True)]
    history = [rated(Taste.SOUR, shot) for shot in shots[:2]]
    assert advise(Taste.SOUR, shots[2], history=history).primary.lever is Lever.FINER


def test_four_misses_point_to_the_beans():
    history: list[Rating] = []
    for ratio, temp in ((1.7, 92), (1.9, 92), (2.1, 92), (2.1, 94)):
        shot = brew(7, ratio, temp=temp)
        history.append(Rating(Taste.SOUR, shot, advise(Taste.SOUR, shot, history=history).primary))
    assert Lever.BEANS not in [r.change.lever for r in history]

    advice = advise(Taste.SOUR, brew(7, 2.1, temp=95), history=history)
    assert advice.reason is Reason.STUCK
    assert advice.primary.lever is Lever.BEANS
    assert advice.alternative is not None

    history.append(Rating(Taste.SOUR, brew(7, 2.1, temp=95), advice.primary))
    assert advise(Taste.SOUR, brew(7, 2.1, temp=95), history=history).reason is not Reason.STUCK


def test_beans_are_not_the_alternative_to_beans():
    """„Fad“ rät bei passenden Messwerten schon von sich aus zu anderen Bohnen."""
    history = [Rating(Taste.FLAT, brew(7), Change(Lever.HOTTER))] * 4
    advice = advise(Taste.FLAT, brew(7), history=history)
    assert advice.reason is Reason.STUCK
    assert levers(advice) == (Lever.BEANS, Lever.HOTTER)


def test_there_is_always_an_answer():
    """Auch wenn bei diesen Bohnen schon alles versucht wurde."""
    history: list[Rating] = []
    for taste in COMPLAINTS * 5:
        advice = advise(taste, brew(7), history=history)
        assert advice.primary is not None
        history.append(Rating(taste, brew(7), advice.primary))


# ---------------------------------------------------------------------- Vorlage: der letzte gute Bezug


def test_settings_changed_since_the_last_good_shot():
    history = [Rating(Taste.GOOD, brew(7, 2.0, temp=92, grind=11), None)]
    advice = advise(Taste.BITTER, brew(7, 2.4, temp=94, grind=11), history=history)
    assert advice.reason is Reason.LAST_GOOD_SETTINGS
    assert advice.changes == (
        Change(Lever.LESS_YIELD, pytest.approx(43.2), 36),
        Change(Lever.COOLER, 94, 92),
    )


def test_last_good_settings_that_failed_since():
    """Neue Bohnen, ohne es zu sagen: Die alten Einstellungen sind dann keine Vorlage mehr."""
    history = [
        Rating(Taste.GOOD, brew(7, 2.0), None),
        rated(Taste.SOUR, brew(7, 2.0)),
    ]
    advice = advise(Taste.SOUR, brew(7, 2.2), history=history)
    assert advice.primary == Change(Lever.MORE_YIELD, pytest.approx(39.6), pytest.approx(45))


def test_other_profile_is_no_reference():
    history = [Rating(Taste.GOOD, brew(9, 2.4, control=Control.PRESSURE), None)]
    assert advise(Taste.SOUR, brew(7), history=history) == advise(Taste.SOUR, brew(7))


def test_same_profile_despite_small_differences():
    """Bei einer Druckrampe hängt der mittlere Zieldruck davon ab, wie lange der Bezug lief."""
    ramp = {"control": Control.PRESSURE, "flow": 1.8}
    history = [Rating(Taste.GOOD, brew(6, 2.0, pressure_target=5.6, **ramp), None)]
    advice = advise(Taste.BITTER, brew(6, 2.4, pressure_target=5.9, **ramp), history=history)
    assert advice.reason is Reason.LAST_GOOD_SETTINGS


def test_other_dose_is_no_reference():
    """Ein anderes Sieb bremst das Wasser anders, daran liegt es dann und nicht an den Bohnen."""
    good = rated(Taste.GOOD, brew(7.6, setup=Setup(dose_g=18)))
    double = brew(6.4, setup=Setup(dose_g=16))
    assert check(double, [good]).reason is Reason.GRIND
    assert advise(Taste.SOUR, double, history=[good]).last_good is None
    almost = brew(6.4, setup=Setup(dose_g=17.5))
    assert check(almost, [good]).reason is Reason.LAST_GOOD_DRIFT


def test_ageing_beans():
    """Gleiche Einstellungen, weniger Druck als beim letzten guten Bezug: Die Bohnen altern."""
    history = [Rating(Taste.GOOD, brew(7.4), None)]
    advice = advise(Taste.SOUR, brew(6.3), history=history)
    assert advice.reason is Reason.LAST_GOOD_DRIFT
    assert advice.primary.lever is Lever.FINER
    # Passt die Richtung nicht zum Geschmack, gelten die normalen Regeln.
    assert advise(Taste.BITTER, brew(6.3), history=history).reason is not Reason.LAST_GOOD_DRIFT


def test_same_shot_as_the_last_good_one_uses_the_rules():
    history = [Rating(Taste.GOOD, brew(7), None)]
    assert advise(Taste.SOUR, brew(7), history=history) == advise(Taste.SOUR, brew(7))


def test_ageing_is_not_blamed_after_changing_the_grind():
    """Mit Absicht gröber gemahlen: Dann ist weniger Druck keine Alterung."""
    history = [
        Rating(Taste.GOOD, brew(7.4, grind=11), None),
        rated(Taste.SOUR, brew(7.4, grind=11)),
        rated(Taste.SOUR, brew(6.3, grind=12)),
    ]
    assert advise(Taste.SOUR, brew(6.3, grind=12), history=history).reason is Reason.GRIND


# ---------------------------------------------------------------------- Einschätzung ohne Rückmeldung


@pytest.mark.parametrize(
    ("shot", "change"),
    [
        (brew(4.2), Change(Lever.FINER)),
        (brew(9.6), Change(Lever.COARSER)),
        (fast(), Change(Lever.FINER)),
        (brew(7), None),
        (brew(5.5), None),  # am Rand: Darüber entscheidet der Geschmack.
    ],
)
def test_check_judges_the_grind(shot, change):
    advice = check(shot)
    assert (advice.reason, advice.primary) == (Reason.GRIND, change)


@pytest.mark.parametrize(
    ("shot", "reason"),
    [(brew(complete=False), Reason.INCOMPLETE), (brew(4, 9.0), Reason.NOT_ESPRESSO)],
)
def test_check_of_unusable_data(shot, reason):
    assert (check(shot).reason, check(shot).primary) == (reason, None)


def test_check_compares_with_the_last_good_shot():
    """Wem 4,2 bar schmecken, dem ist das nicht zu grob gemahlen."""
    history = [Rating(Taste.GOOD, brew(4.2), None)]
    assert (check(brew(4.4), history).reason, check(brew(4.4), history).primary) == (
        Reason.AS_GOOD, None,
    )
    assert check(brew(3.3), history).reason is Reason.LAST_GOOD_DRIFT
    assert check(brew(3.3), history).primary.lever is Lever.FINER


def test_check_forgets_a_good_shot_that_failed_since():
    history = [Rating(Taste.GOOD, brew(4.2), None), rated(Taste.SOUR, brew(4.4))]
    assert check(brew(4.4), history).reason is Reason.GRIND


def test_check_after_changing_the_grind():
    history = [Rating(Taste.GOOD, brew(7.4, grind=11), None)]
    assert check(brew(6.3, grind=12), history).reason is Reason.GRIND
