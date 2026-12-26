"""Was der Barista sagt und anzeigt."""

from __future__ import annotations

from datetime import datetime
from itertools import product
import re

import pytest

from custom_components.roxy.advice import (
    Advice,
    Brew,
    Change,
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
from custom_components.roxy.analysis import Control, analyse
from custom_components.roxy.phrases import (
    dated,
    describe,
    headline,
    recipe,
    recipe_headline,
    tell,
    unrated,
)

from .common import REPLAY, play
from .test_advice import COMPLAINTS, brew, fast

RECORDED = Brew(analyse(play(REPLAY)), Setup())


def answer(taste: Taste, shot: Brew | None, language: str = "de", **kwargs) -> str:
    return tell(advise(taste, shot, **kwargs), shot, taste, language)


def test_too_sour():
    assert answer(Taste.SOUR, RECORDED) == (
        "Der Mahlgrad passt: 6,4 bar, gut sind 6 bis 9. "
        "Mein Vorschlag: das Brühverhältnis von 1 zu 1,7 auf 1 zu 1,9 stellen, "
        "also 34 statt 31 Gramm. "
        "Etwas mehr Wasser macht ihn milder und holt mehr Süße heraus. "
        "Das geht in der Roxy-App, schalte dafür vorher „Für Roxy-App freigeben“ ein. "
        "Hilft das nicht: die Temperatur von 92 auf 94 Grad stellen."
    )


def test_too_burnt():
    assert answer(Taste.BURNT, RECORDED) == (
        "Verbrannt schmeckt vor allem dunkle Röstung mit heißem Wasser. "
        "Mein Vorschlag: die Temperatur von 92 auf 89 Grad stellen. "
        "Kühleres Wasser löst weniger von den Röststoffen. "
        "Das geht in der Roxy-App, schalte dafür vorher „Für Roxy-App freigeben“ ein. "
        "Hilft das nicht: das Brühverhältnis von 1 zu 1,7 auf 1 zu 1,5 stellen, "
        "also 27 statt 31 Gramm."
    )


def test_grind():
    assert answer(Taste.SOUR, brew(4.2, grind=12)) == (
        "Der Druck lag nur bei 4,2 bar, gut sind 6 bis 9. Der Kaffee ist zu grob gemahlen. "
        "Mein Vorschlag: feiner mahlen, 11 statt 12. "
        "Feiner gemahlen löst das Wasser meist mehr Süße. "
        "Wirf nach dem Verstellen die ersten 3 bis 5 Gramm weg. "
        "Hilft das nicht: das Brühverhältnis von 1 zu 2 auf 1 zu 2,2 stellen, "
        "also 40 statt 36 Gramm."
    )


@pytest.mark.parametrize(
    ("change", "spoken", "shown"),
    [
        (Change(Lever.FINER), "eine Stufe feiner mahlen", "Eine Stufe feiner mahlen"),
        (
            Change(Lever.COARSER, size=Strength.MILD),
            "ein kleines Stück gröber mahlen",
            "Ein kleines Stück gröber mahlen",
        ),
        (
            Change(Lever.FINER, size=Strength.STRONG),
            "zwei Stufen feiner mahlen",
            "Zwei Stufen feiner mahlen",
        ),
        (Change(Lever.COARSER, 11, 11.5), "gröber mahlen, 11,5 statt 11", "Gröber mahlen: 11 → 11,5"),
        (
            Change(Lever.LESS_YIELD, 43.2, 36),
            "das Brühverhältnis von 1 zu 2,4 auf 1 zu 2 stellen, also 36 statt 43 Gramm",
            "Brühverhältnis 1:2,4 → 1:2",
        ),
        (Change(Lever.COOLER, 92.5, 90), "die Temperatur von 92,5 auf 90 Grad stellen",
         "Temperatur 92,5 → 90 °C"),
        (Change(Lever.HOTTER), "die Temperatur um 2 Grad erhöhen", "Temperatur 2 °C höher"),
    ],
)
def test_changes(change, spoken, shown):
    advice = Advice(Reason.GRIND, (change,))
    assert f"Mein Vorschlag: {spoken}. " in tell(advice, brew(7), Taste.SOUR, "de") + " "
    assert headline(advice, brew(7), "de") == shown


def test_back_to_the_last_good_shot():
    history = [Rating(Taste.GOOD, brew(7, 2.0, temp=92), None)]
    shot = brew(7, 2.4, temp=94)
    assert answer(Taste.BITTER, shot, history=history) == (
        "Dein letzter guter Bezug lief mit anderen Einstellungen. "
        "Mein Vorschlag: das Brühverhältnis von 1 zu 2,4 auf 1 zu 2 stellen, "
        "also 36 statt 43 Gramm, und die Temperatur von 94 auf 92 Grad stellen. "
        "Das geht in der Roxy-App, schalte dafür vorher „Für Roxy-App freigeben“ ein."
    )
    assert headline(advise(Taste.BITTER, shot, history=history), shot, "de") == (
        "Brühverhältnis 1:2,4 → 1:2, Temperatur 94 → 92 °C"
    )


def test_too_strong_does_not_talk_about_the_grind():
    """Zu grob gemahlen, aber zu stark: Da hilft mehr Wasser, nicht feineres Pulver."""
    assert answer(Taste.STRONG, brew(4.2)).startswith(
        "Das Brühverhältnis lag bei 1 zu 2. Mein Vorschlag: das Brühverhältnis von 1 zu 2 auf 1 zu 2,2"
    )


def test_ageing_beans():
    history = [Rating(Taste.GOOD, brew(7.4), None)]
    assert answer(Taste.SOUR, brew(6.3), history=history) == (
        "Bei deinem letzten guten Bezug waren es 7,4 bar, jetzt nur 6,3. Meist altern dann die Bohnen. "
        "Mein Vorschlag: eine Stufe feiner mahlen. "
        "Wirf nach dem Verstellen die ersten 3 bis 5 Gramm weg."
    )


def test_good():
    assert answer(Taste.GOOD, brew(7)) == "Freut mich, ich merke mir diesen Bezug als Vorlage."
    assert answer(Taste.GOOD, None) == "Freut mich!"
    assert answer(Taste.GOOD, brew(complete=False)) == "Freut mich!"
    assert headline(advise(Taste.GOOD, brew(7)), brew(7), "de") == "So lassen"


def test_rule_of_thumb_without_a_shot():
    assert answer(Taste.SOUR, None) == (
        "Ich habe noch keinen Bezug mitgelesen. "
        "Als Faustregel hilft: eine Stufe feiner mahlen. "
        "Feiner gemahlen löst das Wasser meist mehr Süße. "
        "Wirf nach dem Verstellen die ersten 3 bis 5 Gramm weg. "
        "Hilft das nicht: die Temperatur um 2 Grad erhöhen."
    )


@pytest.mark.parametrize(
    ("shot", "shown", "text"),
    [
        (
            brew(4.2), "Eine Stufe feiner mahlen",
            "Der Druck lag nur bei 4,2 bar, gut sind 6 bis 9. Der Kaffee ist zu grob gemahlen. "
            "Mein Vorschlag: eine Stufe feiner mahlen. Schmeckt er dir, lass alles, wie es ist.",
        ),
        (
            brew(7), "Mahlgrad passt",
            "Der Mahlgrad passt: 7 bar, gut sind 6 bis 9. "
            "Schmeckt er dir nicht, sag zum Beispiel „Kaffee zu sauer“.",
        ),
        (
            fast(), "Eine Stufe feiner mahlen",
            "Der Espresso lief mit 3,4 Millilitern pro Sekunde zu schnell durch. "
            "Der Kaffee ist zu grob gemahlen. "
            "Mein Vorschlag: eine Stufe feiner mahlen. Schmeckt er dir, lass alles, wie es ist.",
        ),
    ],
)
def test_after_a_shot(shot, shown, text):
    advice = check(shot)
    assert headline(advice, shot, "de") == shown
    assert unrated(advice, shot, "de") == text


def test_describe_the_last_shot():
    assert describe(RECORDED, "de") == (
        "Der letzte Bezug: 29 Gramm in 25 Sekunden, das ist 1 zu 1,6."
    )


@pytest.mark.parametrize(
    ("when", "text"),
    [
        (datetime(2026, 12, 25, 8, 5), "Der letzte Bezug, den ich kenne, lief um 8:05 Uhr."),
        (datetime(2026, 12, 24, 18, 30), "Der letzte Bezug, den ich kenne, lief gestern um 18:30 Uhr."),
        (datetime(2026, 11, 3, 7, 0), "Der letzte Bezug, den ich kenne, lief am 3.11. um 7:00 Uhr."),
    ],
)
def test_date_of_an_older_shot(when, text):
    assert dated(when, datetime(2026, 12, 25, 14, 0), "de") == text


def test_date_of_an_older_shot_in_english():
    now = datetime(2026, 12, 25, 14, 0)
    assert dated(now.replace(hour=8), now, "en") == "The last shot I know of was at 8:00."
    assert dated(datetime(2026, 11, 3, 7), now, "en") == "The last shot I know of was on 3 November at 7:00."


def test_english():
    assert answer(Taste.SOUR, RECORDED, "en") == (
        "The grind is right: 6.4 bar, 6 to 9 is good. "
        "My suggestion: change the brew ratio from 1 to 1.7 to 1 to 1.9, "
        "so 34 instead of 31 grams. "
        "A little more water makes it milder and brings out more sweetness. "
        "You can do that in the Roxy app, first turn on “Release for Roxy app”. "
        "If that does not help: change the temperature from 92 to 94 degrees."
    )
    # Andere Sprachen bekommen Englisch.
    assert answer(Taste.SOUR, RECORDED, "fr") == answer(Taste.SOUR, RECORDED, "en-GB")
    assert answer(Taste.SOUR, RECORDED, "de-CH") == answer(Taste.SOUR, RECORDED, "de")


@pytest.mark.parametrize("language", ["de", "en"])
def test_every_combination_is_a_clean_text(language):
    """Keine Lücken in den Tabellen, keine Platzhalter und keine krummen Zahlen."""
    shots = [None, brew(complete=False), brew(4, 9.0), brew(7, weight=20), brew(7, drop=1.6)]
    shots += [
        brew(pressure, ratio, control=control, flow=flow, temp=temp, brew_temp=temp + off,
             setup=Setup(roast=roast, dose_g=17.3))
        for pressure, control, flow, ratio, roast, temp, off in product(
            (3.2, 4.2, 5.5, 7, 8.5, 9.6), Control, (0.4, 1.6, 3.0), (1.234, 1.75, 2.0, 2.7),
            (None, *Roast), (88, 91.5, 95), (-3, 0, 3),
        )
    ]
    texts, headlines = set(), set()
    for shot in shots:
        good = [] if shot is None else [Rating(Taste.GOOD, shot, None)]
        for taste, history in product(Taste, ([], good)):
            advice = advise(taste, shot, history=history)
            texts.add(tell(advice, shot, taste, language))
            headlines.add(headline(advice, shot, language))
        if shot is not None:
            texts.add(unrated(check(shot), shot, language))
            texts.add(describe(shot, language))
            headlines.add(headline(check(shot), shot, language))

    number = r"\d+,\d+" if language == "de" else r"\d+\.\d+"
    wrong = r"\d+\.\d+" if language == "de" else r"\d+,\d+"
    for text in texts | headlines:
        assert not re.search(r"[{}]|None|  |\.\.|\s[.,]", text), text
        assert not re.search(wrong, text), text
        assert all(len(n) <= 4 for n in re.findall(number, text)), text
        assert text[0].isupper() or text[0].isdigit(), text
    assert all(text.endswith((".", "!")) for text in texts)
    assert max(map(len, headlines)) <= 100
    assert max(map(len, texts)) <= 520


def test_recipe_of_other_beans():
    shot = brew(7, 2.0, grind=11.5)
    assert recipe(shot, "Kenia", "en") == (
        "Your last good shot with Kenia used grind setting 11.5, 92 degrees and "
        "a brew ratio of 1 to 2. Go back to these settings."
    )
    assert recipe_headline(shot, "en") == "Last good: grind 11.5 · 92 °C · 1:2"
    assert recipe(brew(7), "Kenia", "de").startswith(
        "Dein letzter guter Bezug mit Kenia lief mit 92 Grad und einem Brühverhältnis von 1 zu 2."
    )


@pytest.mark.parametrize("taste", COMPLAINTS)
def test_every_answer_names_a_suggestion(taste):
    assert "Mein Vorschlag: " in answer(taste, brew(7))
