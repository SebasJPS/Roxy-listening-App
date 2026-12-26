"""Sprache: Sätze wie „Kaffee zu sauer“ in Assist, ganz ohne eigene Automation."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from homeassistant.components import conversation
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import intent
from homeassistant.setup import async_setup_component

from custom_components.roxy.advice import Strength, Taste
from custom_components.roxy.barista import Barista
from custom_components.roxy.const import DOMAIN

from .common import REPLAY, MockConfigEntry, advance, pump_run

TASTES: dict[Taste, tuple[str, ...]] = {
    Taste.SOUR: (
        "Kaffee zu sauer",
        "Kaffee zu Sauer.",
        "Kaffee zur Sauer",  # so versteht es die Spracherkennung manchmal
        "Kaffee sauer",
        "Der Kaffee ist zu sauer.",
        "Der Kaffee ist mir zu sauer",
        "Mein Espresso schmeckt sauer",
        "Hey, der Kaffee ist zu sauer!",
        "Mein Kaffee ist heute schon wieder viel zu sauer",
        "Der Espresso schmeckt immer noch ein bisschen zu sauer",
        "Der Kaffee eben war zu sauer",
        "Warum ist mein Kaffee so sauer?",
        "Heute ist der Kaffee zu sauer",
        "Ich finde den Kaffee zu sauer",
        "Kaffee zu sauer, was soll ich ändern?",
        "Der letzte Bezug war säuerlich",
        "Der Kaffee schmeckt nach Zitrone",
        "zu sauer",
        "Das ist zu sauer",
        "Er schmeckt sauer",
        "Der war zu sauer",
        "Igitt, ist der Kaffee sauer!",
        "Der Kaffee von eben hat sauer geschmeckt",
        "Der Kaffee hat zu viel Säure",
        "Der Kaffee ist sauer und salzig",
        "Kaffee zu stark und zu sauer",
        "Hey Roxy, mein Kaffee ist zu sauer",
        "Ich finde, der Kaffee ist zu sauer",
        "Jetzt ist der Kaffee zu sauer",
        "Jetzt ist er zu sauer",
        "Der Kaffee ist jetzt noch saurer als vorher",
        "Der Kaffee ist ganz schön sauer",
        "Der Kaffee ist einen Tick zu sauer",
        "Der Latte Macchiato ist zu sauer",
        "Der Kaffee schmeckt wie Zitronensaft",
        "Zu viel Säure im Kaffee",
        "Mein Kaffee ist zu sauer, was mache ich falsch?",
        "Was tun, wenn der Kaffee zu sauer ist?",
        "Was kann ich machen, wenn mein Kaffee sauer schmeckt?",
        "Der Kaffee soll weniger sauer sein",
        "Wie wird mein Kaffee weniger sauer?",
        "Coffee too sour",
        "The coffee is too sour.",
        "My last espresso was a bit too acidic",
        "Why is my coffee so sour?",
        "It's too sour",
        "Hey Roxy, my coffee is too sour",
        "Now the coffee is too sour",
        "What can I do if my coffee is too sour?",
        "How do I make my coffee less sour?",
    ),
    Taste.BITTER: (
        "Kaffee zu bitter",
        "Der Kaffee war leider sehr bitter",
        "Mir ist der Espresso zu bitter",
        "Der Kaffee ist bitterer als sonst",
        "Der Kaffee hat zu viele Bitterstoffe",
        "Wie bekomme ich den Kaffee weniger bitter?",
        "zu bitter",
        "Der Kaffee ist bitter und stark",
        "Kaffee zu stark und zu bitter",
        "The coffee is bitter and strong",
        "coffee tastes bitter",
        "This shot tastes really bitter",
    ),
    Taste.BURNT: (
        "Kaffee zu verbrannt",
        "Kaffee schmeckt verbrannt",
        "Mein Espresso ist verbrannt",
        "Der Kaffee schmeckt total verbrannt",
        "Kaffee angebrannt",
        "Der Kaffee schmeckt rauchig",
        "Der Kaffee schmeckt nach Asche",
        "Der Espresso schmeckt nach verbranntem Toast",
        "Der Kaffee ist bitter und verbrannt",
        "Der Kaffee ist bitter und schmeckt verbrannt",
        "Kaffee schmeckt nach verbrannt",
        "The coffee is bitter and burnt",
        "My espresso tastes burnt",
        "The coffee tastes like ash",
    ),
    Taste.SOUR_AND_BITTER: (
        "Kaffee sauer und bitter",
        "Der Kaffee ist zu bitter und zu sauer",
        "Der Espresso schmeckt gleichzeitig sauer und bitter",
        "Der Kaffee ist sauer und bitter zugleich",
        "Der Kaffee schmeckt sauer, aber auch bitter",
        "Der Kaffee ist sowohl sauer als auch bitter",
        "The coffee is sour and bitter",
    ),
    Taste.SOUR_AND_WATERY: (
        "Kaffee sauer und dünn",
        "Der Kaffee ist dünn und sauer",
        "Kaffee zu wässrig und zu sauer",
        "The coffee is sour and watery",
        "Coffee too weak and too sour",
    ),
    Taste.WATERY: (
        "Kaffee zu wässrig",
        "Der Kaffee ist dünn und bitter",
        "Der Kaffee schmeckt fad und dünn",
        "The coffee is bitter and weak",
        "Kaffee zu dünn",
        "Der Kaffee ist zu schwach",
        "Der Kaffee schmeckt wie Wasser",
        "Der Espresso ist ziemlich lasch",
        "Der Kaffee ist nicht stark genug",
        "Der Kaffee ist zu mild",
        "Der Kaffee könnte stärker sein",
        "Wie wird mein Kaffee stärker?",
        "coffee too weak",
        "My coffee is not strong enough",
        "The coffee is watery",
    ),
    Taste.STRONG: (
        "Kaffee zu stark",
        "Der Espresso ist mir viel zu kräftig",
        "Der Kaffee soll milder werden",
        "coffee too strong",
    ),
    Taste.DRY: (
        "Kaffee zu trocken",
        "Der Kaffee ist bitter und trocken",
        "The coffee is bitter and dry",
        "Der Kaffee macht die Zunge pelzig",
        "Der Kaffee ist pelzig",
        "Der Kaffee zieht mir den Mund zusammen",
        "The coffee tastes dry",
        "The espresso is too astringent",
    ),
    Taste.SALTY: ("Kaffee salzig", "Der Espresso schmeckt salzig", "coffee too salty"),
    Taste.FLAT: (
        "Kaffee zu fad",
        "Der Kaffee schmeckt fade",
        "Der Kaffee schmeckt nach nichts",
        "Der Kaffee hat keinen Geschmack",
        "Der Kaffee hat kein Aroma",
        "Der Espresso ist langweilig",
        "The coffee tastes flat",
    ),
    Taste.GOOD: (
        "Kaffee gut",
        "Der Kaffee ist gut",
        "Der Kaffee schmeckt",
        "Der Kaffee schmeckt mir",
        "Der Espresso schmeckt richtig gut",
        "Der Kaffee war heute perfekt!",
        "Kaffee ist super",
        "Der Kaffee ist okay",
        "Der Kaffee passt so",
        "Das war ein guter Kaffee",
        "Leckerer Kaffee",
        "Er schmeckt gut",
        "Schmeckt gut",
        "Jetzt schmeckt der Kaffee",
        "Jetzt ist der Kaffee perfekt",
        "Der Kaffee schmeckt schon viel besser",
        "Ich mag den Kaffee so",
        "The coffee is great",
        "The espresso tastes very good",
        "Good coffee",
    ),
}

STRENGTHS = {
    "Kaffee zu sauer": Strength.NORMAL,
    "Der Kaffee ist ziemlich sauer": Strength.NORMAL,
    "Kaffee etwas zu sauer": Strength.MILD,
    "Der Kaffee ist ein bisschen zu stark": Strength.MILD,
    "Der Kaffee ist leicht bitter": Strength.MILD,
    "Der Kaffee ist einen Tick zu bitter": Strength.MILD,
    "Der Kaffee hat zu viel Säure": Strength.NORMAL,
    "Der Kaffee hat zu wenig Geschmack": Strength.NORMAL,
    "Der Kaffee hat viel zu viel Säure": Strength.STRONG,
    "Der Kaffee ist mega sauer": Strength.STRONG,
    "Der Kaffee ist viel zu bitter": Strength.STRONG,
    "Kaffee schmeckt total verbrannt": Strength.STRONG,
    "Der Kaffee ist sehr sauer!": Strength.STRONG,
    "The coffee is a little too sour": Strength.MILD,
    "The coffee is way too bitter": Strength.STRONG,
}

REVIEWS = (
    "Wie war der letzte Kaffee?",
    "Wie war mein Espresso?",
    "Wie war der letzte Bezug",
    "Wie wird mein Kaffee besser?",
    "Wie ist mein letzter Bezug gelaufen?",
    "Was soll ich am Kaffee ändern?",
    "Was empfiehlst du für meinen Kaffee?",
    "Wie kann ich meinen Kaffee verbessern?",
    "Wie bekomme ich den Kaffee besser hin?",
    "Der Kaffee läuft zu schnell durch",
    "Der Kaffee läuft nicht durch",
    "Der Espresso läuft viel zu langsam",
    "Der Espresso kommt zu langsam",
    "Der Kaffee ist zu schnell durchgelaufen",
    "Der Kaffee war zu schnell durch",
    "Der Bezug war zu langsam",
    "Der Bezug dauert zu lange",
    "Es kommt kein Kaffee raus",
    "Der Kaffee tröpfelt nur",
    "Was sagst du zu meinem Kaffee?",
    "Was sagt der Barista?",
    "Frag den Barista",
    "Was soll ich an der Mühle ändern?",
    "Passt der Mahlgrad?",
    "Ist der Mahlgrad richtig?",
    "Wie ist mein Mahlgrad?",
    "Welchen Mahlgrad soll ich nehmen?",
    "Mahlgrad zu grob",
    "Soll ich feiner mahlen?",
    "Soll ich feiner oder gröber mahlen?",
    "Wie fein soll ich mahlen?",
    "How was the last shot?",
    "How was my coffee?",
    "The coffee runs too fast",
    "Should I grind finer?",
    "Is the grind right?",
)

BAD = (
    "Der Kaffee schmeckt nicht",
    "Der Kaffee schmeckt mir nicht",
    "Kaffee schmeckt nicht gut",
    "Der Kaffee ist nicht gut",
    "Der Kaffee schmeckt komisch",
    "Mir schmeckt der Kaffee nicht",
    "Ich mag den Kaffee nicht",
    "Der Kaffee schmeckt nicht so toll",
    "Der Kaffee ist ungenießbar",
    "Der Kaffee schmeckt anders als sonst",
    "I don't like the coffee",
    "I don’t like the coffee",
    "The coffee tastes bad",
    "The coffee is not good",
)

NEW_BEANS = (
    "Neue Bohnen",
    "Ich habe neue Bohnen",
    "Neue Bohnen in der Mühle",
    "Ich habe neue Bohnen eingefüllt",
    "Ich habe die Bohnen gewechselt",
    "Neuer Kaffee in der Mühle",
    "Andere Bohnen",
    "Bohnen gewechselt",
    "Ich nehme jetzt andere Bohnen",
    "In der Mühle sind neue Bohnen",
    "Neue Kaffeesorte",
    "Ich habe eine andere Sorte Bohnen",
    "New beans",
    "I have new beans",
)

OTHER = (
    "sauer",
    "Ich bin sauer",
    "Der Kaffee ist nicht zu sauer",
    "Der Kaffee ist nicht mehr sauer",
    "Er ist noch sauer",
    "Ist der Kaffee gut?",
    "Schmeckt der Kaffee?",
    "Ich mag Kaffee",
    "Der Kaffee ist zu teuer",
    "Der Kaffee ist zu heiß",
    "Die Milch ist sauer",
    "Kaffee kochen",
    "Kaffee an",
    "Kaffee stark",
    "Mach mir einen starken Kaffee",
    "Schalte den Kaffee ein",
    "Kaffeemaschine einschalten",
    "Der Kaffee ist fertig",
    "Der Kaffee ist alle",
    "Der Kaffee ist nicht fertig",
    "Ist noch Kaffee da?",
    "Wann war der letzte Kaffee?",
    "Neuer Kaffee",
    "Setze Kaffee auf die Einkaufsliste",
    "Setze Kaffee und Bitter Lemon auf die Einkaufsliste",
    "Setze neue Bohnen auf die Einkaufsliste",
    "Ich habe neue Bohnen gekauft",
    "Neue Bohnen gekauft",
    "Wechsle zu Radio Paradiso",
    "Ich habe wieder Milch im Kühlschrank",
    "Was ist in der Küche?",
    "Welche Bohnen soll ich kaufen?",
    "Wir brauchen neue Bohnen",
    "Kaffee mahlen",
    "Das Licht soll stärker sein",
    "Die Musik ist besser",
    "Das ist zu stark",
    "Zu trocken",
    "Das Licht ist zu schwach",
    "Das ist gut",
    "Wie war der letzte Film",
    "The light is too weak",
    "I like coffee",
    "I don't like coffee",
    "Is the coffee good?",
    "Put coffee on the shopping list",
    "That's good",
)


async def _say(hass: HomeAssistant, text: str, language: str = "de") -> str | None:
    """Antwort von Assist; None, wenn es den Satz nicht versteht."""
    result = await conversation.async_converse(hass, text, None, Context(), language=language)
    if result.response.response_type is intent.IntentResponseType.ERROR:
        return None
    return result.response.speech["plain"]["speech"]


NAMED_BEANS = (
    "Neue Bohnen namens {}",
    "Ich habe neue Bohnen namens {}.",
    "Ich habe jetzt neue Bohnen mit dem Namen {}",
    "Die neue Sorte Bohnen heißt {}",
    "New beans called {}",
)
CHANGE_BEANS = (
    "Wechsle zu den Bohnen Brasil Santos",
    "Wechsel die Bohnen zu Brasil Santos.",
    "Bohnen wechseln zu brasil santos",
    "Ich nehme jetzt die Bohnen Brasil Santos",
    "Ich benutze wieder die Bohnen Brasil",
    "Ich habe die Bohnen Brasil Santos eingefüllt",
    "Ich habe jetzt wieder die Bohnen Brasil Santos in der Mühle",
    "Ich habe wieder Brasil Santos in der Mühle",
    "In der Mühle sind jetzt die Bohnen Brasil Santos",
    "In der Mühle ist wieder Brasil Santos",
    "Switch the beans to Brasil Santos",
    "Switch to the Brasil Santos beans",
    "I'm using the Brasil Santos beans again",
)
WHICH_BEANS = (
    "Welche Bohnen sind in der Mühle?",
    "Welche Bohnen sind gerade drin?",
    "Welche Bohnen habe ich?",
    "Welcher Kaffee ist in der Mühle?",
    "Was ist in der Mühle?",
    "Which beans are in the grinder?",
)


@pytest.fixture
async def assist(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    await hass.async_block_till_done()  # erst danach sind die Sätze angemeldet


@pytest.fixture
def barista(assist: None, roxy: SimpleNamespace) -> Barista:
    return roxy.entry.runtime_data.barista


async def _brew(hass: HomeAssistant, roxy: SimpleNamespace, lines: list[str]) -> None:
    for line in lines:
        roxy.clients[-1].send(line)
    await advance(hass, 5)


async def test_requested_sentences(
    hass: HomeAssistant, roxy: SimpleNamespace, barista: Barista
) -> None:
    await _brew(hass, roxy, REPLAY)
    assert "das Brühverhältnis von 1 zu 1,7 auf 1 zu 1,9 stellen" in await _say(
        hass, "Kaffee zu sauer"
    )
    assert "die Temperatur von 92 auf 89 Grad stellen" in await _say(hass, "Kaffee zu verbrannt")
    assert hass.states.get("select.roxy_espresso_taste").state == "burnt"


async def test_understands_every_taste(hass: HomeAssistant, barista: Barista) -> None:
    wrong = {}
    for taste, sentences in TASTES.items():
        for sentence in sentences:
            barista.async_rate(None)
            answer = await _say(hass, sentence)
            if barista.taste is not taste or not answer:
                wrong[sentence] = (barista.taste, answer)
    assert not wrong


async def test_understands_how_much(hass: HomeAssistant, barista: Barista) -> None:
    understood = {}
    for sentence in STRENGTHS:
        assert await _say(hass, sentence)
        understood[sentence] = barista.strength
    assert understood == STRENGTHS


async def test_ignores_other_sentences(hass: HomeAssistant, barista: Barista) -> None:
    for sentence in OTHER:
        with patch.object(Barista, "answer") as answer, patch.object(Barista, "review") as review:
            await _say(hass, sentence)
        assert barista.taste is None, sentence
        assert not answer.called and not review.called, sentence


async def test_review_of_the_last_shot(
    hass: HomeAssistant, roxy: SimpleNamespace, barista: Barista
) -> None:
    assert await _say(hass, "Wie war der letzte Kaffee?") == (
        "Ich habe noch keinen Bezug mitgelesen."
    )
    await _brew(hass, roxy, REPLAY)
    answers = {sentence: await _say(hass, sentence) for sentence in REVIEWS}
    assert {s: a for s, a in answers.items() if a is None or "29 Gramm" not in a} == {}
    assert barista.taste is None


async def test_asks_for_the_taste(hass: HomeAssistant, barista: Barista) -> None:
    answers = {sentence: await _say(hass, sentence) for sentence in BAD}
    assert {s: a for s, a in answers.items() if a is None or "Wie schmeckt er denn?" not in a} == {}
    assert barista.taste is None


async def test_new_beans(hass: HomeAssistant, roxy: SimpleNamespace, barista: Barista) -> None:
    for sentence in NEW_BEANS:
        barista.async_rate(Taste.SOUR)
        assert (await _say(hass, sentence) or "").startswith("Alles klar, neue Bohnen."), sentence
        assert barista.taste is None


async def test_new_beans_with_a_name(
    hass: HomeAssistant, roxy: SimpleNamespace, barista: Barista
) -> None:
    for number, sentence in enumerate(NAMED_BEANS, start=1):
        await _brew(hass, roxy, pump_run(7))
        answer = await _say(hass, sentence.format(f"Sorte{number} Santos"))
        assert (answer or "").startswith(f"Alles klar, Sorte{number} Santos"), sentence
        assert barista.current.name == f"Sorte{number} Santos", sentence
    assert len(barista.beans) == len(NAMED_BEANS) + 1


async def test_names_the_beans(hass: HomeAssistant, roxy: SimpleNamespace, barista: Barista) -> None:
    for name in ("Brasil", "Kenia"):
        await _brew(hass, roxy, pump_run(7))
        assert "„Die Bohnen heißen Brasil“" in await _say(hass, "Neue Bohnen")
        assert await _say(hass, f"Die neuen Bohnen heißen {name}.") == (
            f"Alles klar, die Bohnen in der Mühle heißen jetzt {name}."
        )
    assert [beans.name for beans in barista.beans] == [None, "Brasil", "Kenia"]
    assert "gibt es schon" in await _say(hass, "Die Bohnen heißen Brasil")


async def test_changes_the_beans(hass: HomeAssistant, roxy: SimpleNamespace, barista: Barista) -> None:
    barista.async_new_beans("Brasil Santos")
    brasil = barista.current.id
    await _brew(hass, roxy, pump_run(7))
    await _say(hass, "Kaffee gut")
    kenia = barista.async_new_beans("Kenia").id
    for sentence in CHANGE_BEANS:
        barista.async_select_beans(kenia)
        assert await _say(hass, sentence) == (
            "Alles klar, Brasil Santos ist in der Mühle. Dein letzter guter Bezug mit "
            "Brasil Santos lief mit 92 Grad und einem Brühverhältnis von 1 zu 2. "
            "Stell alles wieder so ein."
        ), sentence
        assert barista.current.id == brasil, sentence
    assert len(barista.beans) == 2


async def test_unknown_beans(hass: HomeAssistant, barista: Barista) -> None:
    barista.async_new_beans("Brasil")
    barista.async_new_beans("Kenia")
    assert await _say(hass, "Wechsle zu den Bohnen Lavazza") == (
        "Bohnen mit dem Namen Lavazza kenne ich nicht. Gespeichert sind Brasil und Kenia. "
        "Für neue sag „Neue Bohnen namens Lavazza“."
    )
    assert barista.current.name == "Kenia"


async def test_which_beans(hass: HomeAssistant, roxy: SimpleNamespace, barista: Barista) -> None:
    barista.async_new_beans("Kenia")
    for sentence in WHICH_BEANS:
        assert await _say(hass, sentence) == (
            "In der Mühle ist Kenia. Zu Kenia kenne ich noch keinen Bezug."
        ), sentence


async def test_answers_in_the_language_of_the_request(
    hass: HomeAssistant, roxy: SimpleNamespace, barista: Barista
) -> None:
    await _brew(hass, roxy, REPLAY)
    assert (await _say(hass, "Coffee too sour", "en")).startswith("The grind is right")
    assert (await _say(hass, "Kaffee zu sauer", "de-CH")).startswith("Der Mahlgrad passt")


async def test_works_when_assist_starts_later(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    await hass.async_block_till_done()
    assert await _say(hass, "Kaffee zu sauer")


async def test_works_after_reload(hass: HomeAssistant, roxy: SimpleNamespace, assist: None) -> None:
    assert await hass.config_entries.async_reload(roxy.entry.entry_id)
    await hass.async_block_till_done()
    with patch.object(Barista, "async_rate") as rate:
        await _say(hass, "Kaffee zu sauer")
    assert rate.call_count == 1  # nicht mehrfach angemeldet


async def test_machine_not_ready(hass: HomeAssistant, roxy: SimpleNamespace, assist: None) -> None:
    assert await hass.config_entries.async_unload(roxy.entry.entry_id)
    assert await _say(hass, "Kaffee zu sauer") == "Die Roxy ist in Home Assistant gerade nicht bereit."


async def test_two_machines(hass: HomeAssistant, roxy: SimpleNamespace, barista: Barista) -> None:
    """Gemeint ist die Maschine, die zuletzt Kaffee gemacht hat."""
    second = MockConfigEntry(domain=DOMAIN, unique_id="2", data={CONF_ADDRESS: "11:22:33:44:55:66"})
    second.add_to_hass(hass)
    assert await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done()
    assert len(roxy.clients) == 2
    await _brew(hass, roxy, pump_run(7))
    assert await _say(hass, "Kaffee zu sauer")
    assert (barista.taste, second.runtime_data.barista.taste) == (None, Taste.SOUR)
    assert await hass.config_entries.async_unload(second.entry_id)


async def test_failure_is_explained_and_logged(
    hass: HomeAssistant, barista: Barista, caplog: pytest.LogCaptureFixture
) -> None:
    """Eine Ausnahme würde sonst die ganze Assist-Anfrage abbrechen."""
    with patch.object(Barista, "answer", side_effect=RuntimeError("kaputt")):
        assert (await _say(hass, "Kaffee zu sauer")).startswith("Das hat leider nicht geklappt.")
    assert "kaputt" in caplog.text
