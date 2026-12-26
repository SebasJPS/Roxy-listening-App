"""Sprache: Sätze wie „Kaffee zu sauer“ in Assist verstehen.

Angemeldet werden sie über den Helfer, den auch Automationen mit Satz-Auslöser benutzen. Der Barista
antwortet dadurch sofort und ohne Cloud, auch wenn sonst ein Sprachmodell auf Assist hört.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.helpers.script import ScriptRunResult
from homeassistant.helpers.trigger import (
    async_initialize_triggers,
    async_validate_trigger_config,
)
from homeassistant.setup import async_when_setup

from .advice import Strength, Taste
from .barista import Barista, NameTaken, async_current_barista
from .const import DOMAIN
from .phrases import listed, say

_LOGGER = logging.getLogger(__name__)

# Was außer einem Geschmack gemeint sein kann
ASK = "ask"  # schmeckt nicht, aber wonach?
REVIEW = "review"
NEW_BEANS = "new_beans"
CHANGE_BEANS = "change_beans"
NAME_BEANS = "name_beans"
WHICH_BEANS = "which_beans"

# ---------------------------------------------------------------------- Satzbausteine
#
# Schreibweise von hassil: [optional], (a|b). Der ganze Satz muss passen, Satzzeichen und
# Großschreibung sind egal. ü/ue und ß/ss müssen beide dastehen.

# Eindeutig auch ohne „Kaffee“ im Satz: „Das ist zu stark“ könnte dagegen das Licht meinen.
_CLEAR = (
    Taste.SOUR, Taste.BITTER, Taste.BURNT, Taste.SOUR_AND_BITTER, Taste.SOUR_AND_WATERY,
    Taste.SALTY,
)


def _pair(one: str, joined: str, other: str) -> str:
    """Zwei Beschwerden in beliebiger Reihenfolge."""
    return f"({one} {joined} {other}|{other} {joined} {one})"


_AND_DE = "(und|aber|als) [(auch|gleichzeitig|schmeckt)] [zu]"
_STRONG_DE = "(stark|kräftig|kraeftig)"
_THIN_DE = "(wässrig|waessrig|dünn|duenn|schwach)"
_DRY_DE = "(trocken|pelzig)"
_WORDS_DE = {
    Taste.SOUR: (
        "(sauer|saurer|säuerlich|saeuerlich|sauerlich|zu viel (säure|saeure)"
        "|(nach|wie) (zitrone|zitronensaft|essig|säure|saeure)"
        f"|{_pair('sauer', _AND_DE, f'(salzig|{_STRONG_DE})')})"
    ),
    Taste.BITTER: (
        "(bitter|bitterer|herb|zu viel bitterkeit|zu viele bitterstoffe"
        f"|{_pair('bitter', _AND_DE, _STRONG_DE)})"
    ),
    Taste.BURNT: (
        "([(wie|nach)] verbrannt|angebrannt|verkohlt|rauchig|aschig|röstig|roestig"
        "|(nach|wie) (asche|rauch|kohle)|nach verbranntem [(toast|brot|gummi)]"
        f"|{_pair('bitter', _AND_DE, 'verbrannt')})"
    ),
    Taste.SOUR_AND_BITTER: (
        f"[(gleichzeitig|sowohl)] {_pair('sauer', _AND_DE, 'bitter')} [(gleichzeitig|zugleich)]"
    ),
    Taste.SOUR_AND_WATERY: _pair("sauer", _AND_DE, _THIN_DE),
    Taste.WATERY: (
        "(wässrig|wässerig|waessrig|waesserig|wassrig|dünn|duenn|dünner|duenner|schwach|schwächer"
        "|schwaecher|lasch|zu mild|(nach|wie) wasser|nicht (stark|kräftig|kraeftig) genug"
        f"|{_pair(_THIN_DE, _AND_DE, '(bitter|fad|fade)')})"
    ),
    Taste.STRONG: "(stark|kräftig|kraeftig|intensiv|heftig)",
    Taste.DRY: f"({_DRY_DE}|adstringierend|{_pair('bitter', _AND_DE, _DRY_DE)})",
    Taste.SALTY: "(salzig|versalzen|nach salz)",
    Taste.FLAT: (
        "(fad|fade|flach|langweilig|nach nichts|(keinen|kaum|wenig) geschmack"
        "|(kein|kaum|wenig) aroma)"
    ),
    Taste.GOOD: (
        "(gut|besser|super|perfekt|lecker|toll|klasse|prima|spitze|genial|köstlich|koestlich"
        "|hervorragend|ausgezeichnet|fantastisch|wunderbar|großartig|grossartig|genau richtig"
        "|okay|ok|in ordnung)"
    ),
}
# Was sich jemand wünscht, dem es so nicht schmeckt; sonst „weniger …“
_WISH_DE = {
    Taste.WATERY: "(stärker|staerker|kräftiger|kraeftiger)",
    Taste.STRONG: "(milder|schwächer|schwaecher|weniger stark)",
}
_COFFEE_DE = (
    "[(der|den|dem|dieser|diesen|mein|meinen|meinem|dein|unser|unseren)]"
    " [(letzte|letzter|letzten|heutige|heutigen|erste|ersten|zweite|zweiten|neue|neuen)]"
    " (kaffee|kaffe|café|cafe|espresso|cappuccino|cappu|latte [macchiato]|milchkaffee|flat white"
    "|bezug|shot)"
)
_HEY_DE = (
    "[(hey|hallo|okay|ok|also|oh|igitt|boah|puh|oje|hilfe)] [(du|roxy|barista)]"
    " [ich (finde|glaube)]"
)
_WHEN_DE = "[[von] (heute|heute morgen|eben|gerade|vorhin|diesmal|jetzt)]"
_HOW_DE = (
    f"[(mir|uns)] {_WHEN_DE} [(leider|wirklich|aber|irgendwie)]"
    " [(immer noch|noch immer|noch|schon wieder|wieder|schon)]"
    " [(etwas|[(ein|einen|nen)] (bisschen|wenig|tick|hauch)|leicht|ziemlich|ganz schön|ganz schoen"
    "|viel|deutlich|extrem|total|völlig|richtig|echt|super|mega|voll)]"
)
_THAN_DE = "[als (sonst|vorher|gestern|[(das|beim)] (letzte|letztes|letzten) mal)]"
_DO_DE = "(kann|soll|muss) ich [(da|jetzt|dagegen)] (tun|machen|ändern|aendern)"
_THEN_DE = (
    f"{_THAN_DE} [(was {_DO_DE}|was tun|was mache ich [(jetzt|falsch|da|dagegen)]|woran liegt das)]"
)
_IF_DE = f"was ({_DO_DE}|tun|mache ich|hilft) wenn"
_IT_IS_DE = "([(er|es|das|der)] (ist|war)|(jetzt|heute|diesmal) (ist|war) (er|es|das|der))"
_IT_TASTES_DE = "([(er|es|das)] (schmeckt|schmeckte)|(jetzt|heute|diesmal) schmeckt (er|es|das))"
_NOT_DE = "[(leider|gar|überhaupt|ueberhaupt|einfach)] nicht [(so|sehr|besonders)]"
_BAD_DE = (
    "(schlecht|komisch|seltsam|merkwürdig|merkwuerdig|eklig|ekelhaft|widerlich|furchtbar"
    "|schrecklich|grauenhaft|scheußlich|scheusslich|scheiße|scheisse|mies|ungenießbar"
    "|ungeniessbar|anders)"
)
_GRIND_DE = "[(der|mein|den|meinen)] mahlgrad"
_FINER_DE = "(feiner|gröber|groeber)"
_BEANS_DE = (
    "[eine] (neue|andere|frische)"
    " (bohnen|kaffeebohnen|espressobohnen|kaffeesorte|sorte (kaffee|bohnen))"
)
_FILLED_DE = "(in der mühle|in der muehle|drin|eingefüllt|eingefuellt)"
# Hinter {beans} steckt ein beliebiger Name. Die Sätze müssen deshalb auch ohne ihn eindeutig sein:
# Passen zwei Bedeutungen, führt HA beide aus.
_NOW_DE = "[jetzt] [wieder]"

_AND_EN = "(and|but) [also] [too]"
_THIN_EN = "(watery|weak|thin)"
_WORDS_EN = {
    Taste.SOUR: (
        f"(sour|acidic|tart|like (lemon|vinegar)|{_pair('sour', _AND_EN, '(salty|strong)')})"
    ),
    Taste.BITTER: f"(bitter|harsh|{_pair('bitter', _AND_EN, 'strong')})",
    Taste.BURNT: (
        "(burnt|burned|smoky|ashy|like (ash|ashes|smoke)"
        f"|{_pair('bitter', _AND_EN, '(burnt|burned)')})"
    ),
    Taste.SOUR_AND_BITTER: f"[both] {_pair('sour', _AND_EN, 'bitter')}",
    Taste.SOUR_AND_WATERY: _pair("sour", _AND_EN, _THIN_EN),
    Taste.WATERY: (
        "(watery|weak|thin|like water|not strong enough"
        f"|{_pair(_THIN_EN, _AND_EN, '(bitter|flat|bland)')})"
    ),
    Taste.STRONG: "(strong|intense)",
    Taste.DRY: f"(dry|astringent|chalky|{_pair('bitter', _AND_EN, 'dry')})",
    Taste.SALTY: "salty",
    Taste.FLAT: "(flat|bland|dull|boring|like nothing)",
    Taste.GOOD: (
        "(good|great|perfect|delicious|excellent|amazing|fantastic|lovely|nice|awesome|wonderful"
        "|just right)"
    ),
}
_WISH_EN = {Taste.WATERY: "stronger", Taste.STRONG: "(milder|weaker|less strong)"}
_COFFEE_EN = (
    "[(the|my|this|our)] [(last|latest|first|second)] (coffee|espresso|cappuccino|latte|shot)"
)
# „I like coffee“ sagt nichts über diese Tasse.
_THIS_COFFEE_EN = "(the|my|this|our) [(last|latest)] (coffee|espresso|cappuccino|latte|shot)"
_HEY_EN = "[(hey|okay|ok|oh)] [(roxy|barista)] [now]"
_HOW_EN = (
    "[(still|again|today|unfortunately)]"
    " [(a bit|a little|a little bit|slightly|somewhat|quite|pretty|rather|much|way|far|really"
    "|extremely)]"
)
_THEN_EN = "[(today|again|for me)] [what should i (do|change)]"

# Wie viel es stört. Ohne eines dieser Wörter ist die Schrittweite normal.
_MILD = re.compile(
    r"\b(etwas|bisschen|ein wenig|tick|hauch|leicht|bit|little|slightly|somewhat)\b"
)
_STRONG = re.compile(
    r"\b((?<!zu )viel|sehr|total|extrem|völlig|deutlich|richtig|super|mega|voll"
    r"|much|way|far|very|really|extremely)\b"
)


def _taste_de(taste: Taste) -> list[str]:
    word = _WORDS_DE[taste]
    # „Der Kaffee ist stark“ ist eher ein Lob, erst „zu stark“ eine Beschwerde.
    too = "(zu|zur)" if taste is Taste.STRONG else "[(zu|zur|so|sehr|zu sehr|zu stark)]"
    # „Ist der Kaffee gut?“ ist eine Frage, „Ist der Kaffee sauer!“ eine Beschwerde.
    first = (
        "(heute|diesmal|jetzt|endlich|mir|uns)"
        if taste is Taste.GOOD
        else "[(warum|wieso|weshalb|heute|leider|irgendwie|diesmal|jetzt|mir|uns)]"
    )
    sentences = [
        f"{_HEY_DE} {_COFFEE_DE} {_WHEN_DE}"
        " [(ist|is|war|hat|schmeckt|schmeckte|wird|wurde|finde ich)]"
        f" {_HOW_DE} {too} {word} [(geworden|geschmeckt)] {_THEN_DE}",
        f"{_HEY_DE} {first} (ist|is|war|schmeckt|schmeckte) [(mir|uns)] {_COFFEE_DE}"
        f" {_HOW_DE} {too} {word} {_THEN_DE}",
    ]
    if taste is Taste.GOOD:
        return [
            *sentences,
            f"{_HEY_DE} {_IT_TASTES_DE} {_HOW_DE} [sehr] {word}",
            f"{_HEY_DE} {_COFFEE_DE} schmeckt [(mir|uns)] [so]",
            f"{_HEY_DE} {_COFFEE_DE} passt [(so|jetzt)]",
            f"(mir|uns|jetzt|endlich|so) schmeckt [(mir|uns)] {_COFFEE_DE}",
            "ich (mag|liebe) (den|diesen|meinen) (kaffee|espresso) [so]",
            "[das (ist|war)] [ein] [(sehr|richtig|echt)]"
            f" (guter|leckerer|perfekter|toller|super) {_COFFEE_DE}",
        ]
    wish = _WISH_DE.get(taste, f"weniger {word}")
    sentences += [
        f"{_HEY_DE} {_IF_DE} {_COFFEE_DE} {_HOW_DE} {too} {word} (ist|war|schmeckt|wird)",
        f"{_HEY_DE} {_COFFEE_DE} (soll|sollte|könnte|koennte|dürfte|duerfte) {_HOW_DE} {wish}"
        " (sein|werden|schmecken)",
        f"{_HEY_DE} wie (wird|bekomme ich|bekomm ich|kriege ich|krieg ich|mache ich) {_COFFEE_DE}"
        f" {_HOW_DE} {wish} [hin]",
        f"{_HEY_DE} {_IT_TASTES_DE} {_HOW_DE} {too} {word}",
    ]
    if taste in _CLEAR:
        sentences.append(f"{_HEY_DE} [{_IT_IS_DE}] {_HOW_DE} (zu|zur) {word} {_THEN_DE}")
    if taste is Taste.SOUR:
        sentences.append("zu viel (säure|saeure) (im|in meinem) (kaffee|espresso)")
    if taste is Taste.DRY:
        sentences += [
            f"{_COFFEE_DE} macht [(mir|die|den|eine|einen)] [(zunge|mund)] (pelzig|trocken)",
            f"{_COFFEE_DE} macht einen (pelzigen|trockenen) mund",
            f"{_COFFEE_DE} zieht [(mir|einem)] [den] mund zusammen",
        ]
    return sentences


def _taste_en(taste: Taste) -> list[str]:
    word = _WORDS_EN[taste]
    too = "too" if taste is Taste.STRONG else "[(too|very|so)]"
    sentences = [
        f"{_HEY_EN} {_COFFEE_EN} [(is|was|tastes|tasted|came out)]"
        f" {_HOW_EN} {too} {word} {_THEN_EN}",
        f"i find {_COFFEE_EN} {_HOW_EN} {too} {word}",
        f"{_HEY_EN} it (tastes|tasted) {_HOW_EN} {too} {word}",
    ]
    if taste is Taste.GOOD:
        return [
            *sentences,
            f"i (like|love) {_THIS_COFFEE_EN}",
            "[(that was|that's|that’s|this is)] [(a|an)] [(very|really)]"
            f" (good|great|perfect|delicious|excellent|lovely|nice) {_COFFEE_EN}",
        ]
    wish = _WISH_EN.get(taste, f"less {word}")
    sentences += [
        f"why (is|was|does|did) {_COFFEE_EN} [taste] {_HOW_EN} {too} {word}",
        f"what (can|should|do) i do (if|when) {_COFFEE_EN} (is|tastes) {_HOW_EN} {too} {word}",
        f"how (do|can) i (make|get) {_COFFEE_EN} {_HOW_EN} {wish}",
    ]
    if taste in _CLEAR:
        sentences.append(
            f"{_HEY_EN} [(it|that|it's|it’s|that's|that’s)] [(is|was)] {_HOW_EN} too {word}"
        )
    return sentences


SENTENCES: dict[str, list[str]] = {
    **{taste: [*_taste_de(taste), *_taste_en(taste)] for taste in Taste},
    ASK: [
        f"{_HEY_DE} {_COFFEE_DE} {_WHEN_DE} (schmeckt|schmeckte) [(mir|uns)] {_WHEN_DE} {_NOT_DE}"
        " [(gut|lecker|toll|besser)]",
        f"{_HEY_DE} {_COFFEE_DE} {_WHEN_DE} (ist|war) {_WHEN_DE} {_NOT_DE} (gut|lecker|toll|besser)",
        f"{_HEY_DE} {_COFFEE_DE} {_WHEN_DE} (ist|war|schmeckt|schmeckte) {_HOW_DE} [(so|sehr)]"
        f" {_BAD_DE} {_THAN_DE}",
        f"(mir|uns) schmeckt {_COFFEE_DE} {_NOT_DE}",
        f"ich mag (den|diesen|meinen) (kaffee|espresso) {_NOT_DE}",
        f"i (don't|don’t|do not) like {_THIS_COFFEE_EN}",
        f"{_COFFEE_EN} (is|was|tastes|tasted) {_HOW_EN} [so]"
        " (bad|awful|terrible|horrible|disgusting|weird|strange|off)",
        f"{_COFFEE_EN} (isn't|isn’t|wasn't|wasn’t|(is|was) not) [(very|so)] (good|great)",
        f"{_COFFEE_EN} (doesn't|doesn’t|does not) taste [(very|so)] (good|great|right)",
    ],
    REVIEW: [
        f"wie (ist|war|lief|wurde) {_COFFEE_DE} {_WHEN_DE} [(geworden|gelaufen)]",
        f"wie wird {_COFFEE_DE} besser",
        f"wie (kann|soll) ich {_COFFEE_DE} (verbessern|besser machen)",
        f"wie (bekomme|bekomm|kriege|krieg) ich {_COFFEE_DE} besser [hin]",
        f"was (empfiehlst|rätst|raetst|sagst|meinst) du [mir] (für|fuer|bei|zu|zum) {_COFFEE_DE}",
        "(frag [mal]|was (sagt|meint|empfiehlt|rät|raet)) (der|den) barista"
        f" [(zu|zum) {_COFFEE_DE}]",
        "was (soll|kann|muss) ich (am|beim|an meinem|an der|an meiner)"
        " (kaffee|espresso|mahlgrad|mühle|muehle)"
        " (tun|machen|ändern|aendern|verbessern|besser machen|einstellen)",
        # Mahlgrad
        f"[(ist|war|passt|stimmt|wie (ist|war))] {_GRIND_DE} [(ist|war|passt|stimmt)]"
        " [(nicht|so|richtig|gut|okay|ok|in ordnung|[(viel|etwas)] zu (fein|grob))]",
        "(welchen|welcher) mahlgrad (ist richtig|(soll|sollte|brauche|muss) ich"
        " [(nehmen|einstellen)])",
        f"(soll|sollte|muss) ich [(den kaffee|die bohnen)] {_FINER_DE} [oder {_FINER_DE}]"
        " (mahlen|stellen)",
        "wie [(fein|grob)] (soll|sollte|muss) ich [(den kaffee|die bohnen)] mahlen",
        # Durchlauf
        f"{_HEY_DE} {_COFFEE_DE} (läuft|laeuft|lief|kommt|kam|dauert|dauerte) {_HOW_DE}"
        " [(zu|so|sehr)] (schnell|langsam|lange|kurz|nicht|kaum) [(durch|raus|heraus)]",
        f"{_HEY_DE} {_COFFEE_DE} (ist|war) {_HOW_DE} (zu|so|sehr)"
        " (schnell|langsam|lang|kurz) [(durch|durchgelaufen|gelaufen)]",
        f"{_HEY_DE} {_COFFEE_DE} (ist|war) (nicht|kaum) (durchgelaufen|gelaufen)",
        f"{_HEY_DE} {_COFFEE_DE} (tropft|tröpfelt|troepfelt) [nur] [(raus|heraus|durch)]",
        f"{_HEY_DE} es (kommt|kam|läuft|laeuft|lief) (kein|kaum) {_COFFEE_DE}"
        " [(raus|heraus|durch)]",
        f"how (is|was) {_COFFEE_EN}",
        f"how (can|do) i (improve|make) {_COFFEE_EN} [better]",
        f"{_COFFEE_EN} (runs|ran|is running|was running) {_HOW_EN} [(too|so|very)]"
        " (fast|slow|quickly|slowly)",
        "(is|how is) the grind [(right|okay|ok|too (fine|coarse))]",
        "should i grind (finer|coarser) [or (finer|coarser)]",
    ],
    NEW_BEANS: [
        "[((ich|wir) (habe|hab|haben|nehme|nehmen|benutze|benutzen|verwende|verwenden)"
        f"|das sind|es sind|das ist)] [jetzt] {_BEANS_DE} [{_FILLED_DE}]",
        f"in der (mühle|muehle) (sind|ist) [jetzt] {_BEANS_DE}",
        f"[(ich habe|ich hab|wir haben|es ist)] [jetzt] (neuer|neuen|anderer|anderen) kaffee {_FILLED_DE}",
        "[(ich habe|ich hab|wir haben)] [die] (bohnen|kaffeesorte) gewechselt",
        "[(i have|we have|i've got|i’ve got|these are|there are)] (new|different|fresh)"
        " [coffee] beans [in the grinder]",
        f"[(ich|wir) (habe|hab|haben)] [jetzt] {_BEANS_DE} (namens|mit [dem] namen) {{beans}}",
        "[(i have|we have|i've got|i’ve got)] new [coffee] beans (called|named) {beans}",
        "die neue (sorte [(bohnen|kaffee)]|kaffeesorte) (heißt|heisst) {beans}",
    ],
    CHANGE_BEANS: [
        "(wechsle|wechsel|wechseln) [wieder] (zu|auf) (den|die) (bohnen|kaffeebohnen) {beans}",
        "(wechsle|wechsel) [die] (bohnen|kaffeebohnen|kaffeesorte) (zu|auf) {beans}",
        "(bohnen|kaffeebohnen|kaffeesorte) wechseln (zu|auf) {beans}",
        f"(ich|wir) (nehme|nehmen|benutze|benutzen|verwende|verwenden) {_NOW_DE}"
        " die (bohnen|kaffeebohnen) {beans}",
        f"(ich|wir) (habe|hab|haben) {_NOW_DE} die (bohnen|kaffeebohnen) {{beans}} {_FILLED_DE}",
        "(ich|wir) (habe|hab|haben) [jetzt] wieder {beans}"
        " (in der mühle|in der muehle|eingefüllt|eingefuellt)",
        f"in der (mühle|muehle) (ist|sind) {_NOW_DE} die (bohnen|kaffeebohnen) {{beans}}",
        f"jetzt (ist|sind) [wieder] die (bohnen|kaffeebohnen) {{beans}} {_FILLED_DE}",
        "in der (mühle|muehle) (ist|sind) [jetzt] wieder {beans}",
        f"nimm {_NOW_DE} die (bohnen|kaffeebohnen) {{beans}}",
        "switch [the] [coffee] beans to {beans}",
        "(switch|change) to the {beans} [coffee] beans",
        "(i'm|i’m|i am|we're|we’re|we are) [now] using the {beans} [coffee] beans [(now|again)]",
    ],
    NAME_BEANS: [
        "(die|meine|diese) [neuen] (bohnen|kaffeebohnen|espressobohnen) (heißen|heissen) {beans}",
        "(the|my|these) [new] [coffee] beans are called {beans}",
    ],
    WHICH_BEANS: [
        "welche (bohnen|kaffeebohnen|kaffeesorte) (sind|ist|habe ich|haben wir|nehme ich)"
        f" [(jetzt|gerade)] [{_FILLED_DE}]",
        "(was|welcher kaffee|welche sorte) ist [(jetzt|gerade)] in der (mühle|muehle)",
        "(which|what) [coffee] beans are [currently] in the grinder",
        "what's in the grinder",
    ],
}


# ---------------------------------------------------------------------- Antworten


@callback
def async_setup_voice(hass: HomeAssistant) -> None:
    """Sätze anmelden, sobald Assist läuft, einmal für alle Maschinen."""

    async def register(hass: HomeAssistant, _component: str) -> None:
        config = await async_validate_trigger_config(
            hass,
            [
                {"platform": "conversation", "id": meaning, "command": sentences}
                for meaning, sentences in SENTENCES.items()
            ],
        )
        await async_initialize_triggers(hass, config, answer, DOMAIN, "Roxy", _LOGGER.log)

    # Muss „async def“ sein, sonst verwirft HA den Rückgabewert und sagt nur „Fertig“.
    async def answer(
        run_variables: dict[str, Any], context: Context | None = None
    ) -> ScriptRunResult:
        trigger = run_variables["trigger"]
        language = trigger["user_input"]["language"] or hass.config.language
        try:
            name = trigger["slots"].get("beans", "")
            text = _async_respond(hass, trigger["id"], trigger["sentence"], language, name)
        except Exception:  # sie würde die ganze Assist-Anfrage abbrechen
            _LOGGER.exception("Roxy: Antwort auf „%s“ fehlgeschlagen", trigger["sentence"])
            text = say("failed", language)
        return ScriptRunResult(conversation_response=text, service_response=None, variables={})

    async_when_setup(hass, "conversation", register)


@callback
def _async_respond(
    hass: HomeAssistant, meaning: str, sentence: str, language: str, name: str = ""
) -> str:
    if (barista := async_current_barista(hass)) is None:
        return say("not_ready", language)
    if meaning == ASK:
        return say("ask_taste", language)
    if meaning == REVIEW:
        return barista.review(language)
    if meaning in (NEW_BEANS, CHANGE_BEANS, NAME_BEANS, WHICH_BEANS):
        return _async_beans(barista, meaning, _as_name(name), language)
    barista.async_rate(Taste(meaning), _strength(sentence))
    return barista.answer(language)


@callback
def _async_beans(barista: Barista, meaning: str, name: str, language: str) -> str:
    """Bohnen anlegen, wechseln, benennen oder nennen."""
    if meaning == NEW_BEANS:
        barista.async_new_beans(name)
        if not name:
            return say("new_beans", language)
    if meaning == NAME_BEANS:
        try:
            barista.async_update_beans(barista.current.id, name=name)
        except NameTaken:
            return say("beans_taken", language, beans=name)
        return say("beans_named", language, beans=name)
    if meaning == CHANGE_BEANS:
        if (known := barista.find_beans(name)) is None:
            names = [barista.name(beans, language) for beans in barista.beans]
            return say("beans_unknown", language, said=name, beans=listed(names, language))
        barista.async_select_beans(known.id)
    current = barista.name(barista.current, language)
    intro = "beans_current" if meaning == WHICH_BEANS else "beans_changed"
    return f"{say(intro, language, beans=current)} {barista.recall(language)}"


def _as_name(said: str) -> str:
    """Gesprochener Name, ohne Satzzeichen und mit großem Anfangsbuchstaben."""
    name = said.strip(" .,!?;:„“”\"'")
    return name[:1].upper() + name[1:]


def _strength(sentence: str) -> Strength:
    sentence = sentence.lower()
    if _MILD.search(sentence):
        return Strength.MILD
    return Strength.STRONG if _STRONG.search(sentence) else Strength.NORMAL
