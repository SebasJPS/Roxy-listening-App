"""Was der Barista sagt und anzeigt, auf Deutsch und Englisch.

Reines Python ohne Home-Assistant-Abhängigkeit. Die Texte werden auch vorgelesen, deshalb stehen
Einheiten ausgeschrieben da. Nur `headline` ist für die Anzeige gedacht.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from math import floor

from .advice import (
    COLD_ROOM_C,
    Advice,
    Brew,
    Change,
    Grind,
    Lever,
    Reason,
    Room,
    Taste,
    humidity_explains,
    room_shift,
)

_NO_DATA = (Reason.NO_SHOT, Reason.INCOMPLETE, Reason.NOT_ESPRESSO)
_IN_THE_APP = (Lever.MORE_YIELD, Lever.LESS_YIELD, Lever.HOTTER, Lever.COOLER)
_AT_THE_GRINDER = (Lever.FINER, Lever.COARSER)

# Gesucht wird vom genauen zum allgemeinen Schlüssel, z. B. "why.finer.watery" vor "why.finer".
_DE = {
    "decimal": ",",
    "and": "und",
    # Befund
    "good": "Freut mich, ich merke mir diesen Bezug als Vorlage.",
    "good.no_data": "Freut mich!",
    "no_shot": "Ich habe noch keinen Bezug mitgelesen.",
    "incomplete": "Den letzten Bezug habe ich nicht vollständig mitbekommen.",
    "not_espresso": "Mit 1 zu {ratio} war das kein Espresso.",
    "stuck": "Die letzten Vorschläge haben nicht geholfen, dann liegt es oft an den Bohnen.",
    "as_good.flow": "Der Druck war mit {bar} bar wie bei deinem letzten guten Bezug.",
    "as_good.pressure": "Er lief so schnell durch wie dein letzter guter Bezug.",
    "last_good_settings": "Dein letzter guter Bezug lief mit anderen Einstellungen.",
    "last_good_drift.flow.finer": (
        "Bei deinem letzten guten Bezug waren es {good_bar} bar, jetzt nur {bar}. "
        "Meist altern dann die Bohnen."
    ),
    "last_good_drift.flow": "Bei deinem letzten guten Bezug waren es {good_bar} bar, jetzt {bar}.",
    "last_good_drift.pressure": (
        "Dein letzter guter Bezug lief mit {good_flow} Millilitern pro Sekunde durch, "
        "dieser mit {flow}."
    ),
    "cold": "Das Wasser war mit {brew_temp} Grad deutlich kälter als eingestellt.",
    "hot": "Das Wasser war mit {brew_temp} Grad deutlich heißer als eingestellt.",
    "stopped_early": "Es sind nur {weight} von {target} Gramm durchgelaufen.",
    "channel": (
        "Der Druck ist mittendrin um {drop} bar eingebrochen. "
        "Wahrscheinlich lief das Wasser durch einen Kanal im Kaffee."
    ),
    "grind.flow.too_coarse": (
        "Der Druck lag nur bei {bar} bar, gut sind {good_from} bis 9. "
        "Der Kaffee ist zu grob gemahlen."
    ),
    "grind.flow.soft": "Der Druck war mit {bar} bar eher niedrig, gut sind {good_from} bis 9.",
    "grind.flow.fits": "Der Mahlgrad passt: {bar} bar, gut sind {good_from} bis 9.",
    "grind.flow.high": "Der Druck lag mit {bar} bar am oberen Rand, gut sind {good_from} bis 9.",
    "grind.flow.too_fine": (
        "Der Druck lag bei {bar} bar, gut sind {good_from} bis 9. Der Kaffee ist zu fein gemahlen."
    ),
    "grind.limit": (
        "Die Maschine musste bei {bar} bar den Fluss drosseln. Der Kaffee ist zu fein gemahlen."
    ),
    "grind.pressure.too_coarse": (
        "Der Espresso lief mit {flow} Millilitern pro Sekunde zu schnell durch. "
        "Der Kaffee ist zu grob gemahlen."
    ),
    "grind.pressure.fits": (
        "Der Mahlgrad passt: {flow} Milliliter pro Sekunde, gut sind {flow_from} bis {flow_to}."
    ),
    "grind.pressure.too_fine": (
        "Der Espresso lief mit {flow} Millilitern pro Sekunde zu langsam durch. "
        "Der Kaffee ist zu fein gemahlen."
    ),
    "ratio": "Das Brühverhältnis lag bei 1 zu {ratio}.",
    "long": "Der Espresso war mit 1 zu {ratio} schon lang.",
    "thin": "Mit 1 zu {ratio} läuft viel Wasser in die Tasse.",
    "dense": "Mit 1 zu {ratio} ist der Espresso sehr dicht.",
    "dark": "Dunkle Bohnen geben Bitterstoffe leicht ab.",
    "burnt": "Verbrannt schmeckt vor allem dunkle Röstung mit heißem Wasser.",
    "already_cool": "Die Temperatur ist mit {temp} Grad schon niedrig.",
    "not_overextracted.flow": (
        "Der Druck war mit {bar} bar niedrig, am Mahlgrad liegt es also kaum."
    ),
    "not_overextracted.pressure": (
        "Für bitter lief er eigentlich zu schnell durch. "
        "Wahrscheinlich floss das Wasser durch einen Kanal im Kaffee."
    ),
    "uneven": "Dieser Geschmack entsteht oft, wenn das Wasser ungleichmäßig durchläuft.",
    "data_fits": "Die Messwerte erklären den Geschmack nicht.",
    # Vorschlag
    "suggest": "Mein Vorschlag: {changes}.",
    "rule_of_thumb": "Als Faustregel hilft: {changes}.",
    "otherwise": "Hilft das nicht: {changes}.",
    "do.finer": "feiner mahlen, {after} statt {before}",
    "do.finer.mild": "ein kleines Stück feiner mahlen",
    "do.finer.normal": "eine Stufe feiner mahlen",
    "do.finer.strong": "zwei Stufen feiner mahlen",
    "do.coarser": "gröber mahlen, {after} statt {before}",
    "do.coarser.mild": "ein kleines Stück gröber mahlen",
    "do.coarser.normal": "eine Stufe gröber mahlen",
    "do.coarser.strong": "zwei Stufen gröber mahlen",
    "do.yield": (
        "das Brühverhältnis von 1 zu {ratio_before} auf 1 zu {ratio_after} stellen, "
        "also {after} statt {before} Gramm"
    ),
    "do.more_yield.normal": "ein höheres Brühverhältnis einstellen, also mehr Wasser",
    "do.less_yield.normal": "ein kleineres Brühverhältnis einstellen, also weniger Wasser",
    "do.temp": "die Temperatur von {before} auf {after} Grad stellen",
    "do.hotter.normal": "die Temperatur um 2 Grad erhöhen",
    "do.cooler.normal": "die Temperatur um 2 Grad senken",
    "do.more_coffee": "ein halbes Gramm mehr Kaffee nehmen",
    "do.less_coffee": "ein halbes Gramm weniger Kaffee nehmen",
    "do.dilute": "den Espresso mit 10 bis 15 Gramm heißem Wasser strecken",
    "do.full_shot": "den Bezug einmal ganz durchlaufen lassen",
    "do.flush": "einmal leer spülen und den Bezug dann genauso wiederholen",
    "do.puck": "den Kaffee gleichmäßiger verteilen und gerade andrücken",
    "do.clean": "Sieb, Siebträger und Duschsieb reinigen",
    "do.beans": "andere oder frischere Bohnen probieren",
    "do.weigh": "Kaffee und Getränk einmal nachwiegen",
    "do.water": "einmal anderes Wasser probieren",
    # Warum das hilft
    "why.finer": "Feiner gemahlen löst das Wasser meist mehr Süße.",
    "why.finer.watery": "Feiner gemahlen wird er kräftiger.",
    "why.finer.flat": "Feiner gemahlen wird er kräftiger.",
    "why.finer.sour_and_watery": "Feiner gemahlen wird er kräftiger und süßer.",
    "why.coarser": "Gröber gemahlen läuft das Wasser gleichmäßiger durch.",
    "why.coarser.bitter": "Gröber gemahlen wird er milder.",
    "why.coarser.burnt": "Gröber gemahlen wird er milder.",
    "why.coarser.strong": "Gröber gemahlen wird er milder.",
    "why.more_yield": "Etwas mehr Wasser macht ihn milder und holt mehr Süße heraus.",
    "why.more_yield.strong": "Etwas mehr Wasser macht ihn milder.",
    "why.less_yield": "Weniger Wasser macht ihn kräftiger.",
    "why.less_yield.bitter": "Weniger Wasser löst auch weniger Bitteres.",
    "why.less_yield.dry": "Weniger Wasser löst auch weniger Bitteres.",
    "why.less_yield.burnt": "Ein kürzerer Bezug nimmt weniger rauchige Stoffe mit.",
    "why.hotter": "Heißeres Wasser löst meist mehr Süße.",
    "why.cooler": "Kühleres Wasser löst weniger Bitterstoffe.",
    "why.cooler.burnt": "Kühleres Wasser löst weniger von den Röststoffen.",
    "why.more_coffee": "Mehr Kaffee bremst das Wasser und macht ihn kräftiger.",
    "why.less_coffee": "Weniger Kaffee macht ihn milder.",
    "why.dilute": "Schmeckt er dann, war er nur zu stark.",
    "why.puck": "Dann kommt das Wasser überall gleich gut durch.",
    "why.clean": "Alte Kaffeefette schmecken ranzig und verbrannt.",
    "why.beans": "Am besten schmecken sie etwa eine bis acht Wochen nach der Röstung.",
    "why.beans.burnt": "Sehr dunkle Röstungen schmecken immer etwas verbrannt.",
    "why.weigh": "Die Maschine schätzt das Gewicht nur.",
    "why.water": "Salziger Geschmack kommt oft vom Wasser.",
    # Was dabei zu beachten ist
    "hint.app": "Das geht in der Roxy-App, schalte dafür vorher „Für Roxy-App freigeben“ ein.",
    "hint.grinder": "Wirf nach dem Verstellen die ersten 3 bis 5 Gramm weg.",
    "hint.if_good": "Schmeckt er dir, lass alles, wie es ist.",
    "hint.ask": "Schmeckt er dir nicht, sag zum Beispiel „Kaffee zu sauer“.",
    # Anzeige
    "show.good": "So lassen",
    "show.incomplete": "Bezug unvollständig",
    "show.not_espresso": "Kein Espresso",
    "show.as_good": "Wie beim letzten guten Bezug",
    "show.last_good_drift": "Anders als beim letzten guten Bezug",
    "show.grind.too_coarse": "Mahlgrad zu grob",
    "show.grind.soft": "Mahlgrad eher grob",
    "show.grind.fits": "Mahlgrad passt",
    "show.grind.too_fine": "Mahlgrad zu fein",
    "show.to": "auf",
    "show.finer": "Feiner mahlen: {before} → {after}",
    "show.coarser": "Gröber mahlen: {before} → {after}",
    "show.yield": "Brühverhältnis 1:{ratio_before} → 1:{ratio_after}",
    "show.more_yield.normal": "Mehr Wasser",
    "show.less_yield.normal": "Weniger Wasser",
    "show.temp": "Temperatur {before} → {after} °C",
    "show.hotter.normal": "Temperatur 2 °C höher",
    "show.cooler.normal": "Temperatur 2 °C niedriger",
    "show.more_coffee": "0,5 g mehr Kaffee",
    "show.less_coffee": "0,5 g weniger Kaffee",
    "show.dilute": "Mit heißem Wasser strecken",
    "show.full_shot": "Ganz durchlaufen lassen",
    "show.flush": "Leer spülen und wiederholen",
    "show.puck": "Kaffee gleichmäßiger verteilen",
    "show.clean": "Sieb und Siebträger reinigen",
    "show.beans": "Andere Bohnen probieren",
    "show.weigh": "Kaffee und Getränk nachwiegen",
    "show.water": "Anderes Wasser probieren",
    # Der letzte Bezug
    "describe": "Der letzte Bezug: {weight} Gramm in {seconds} Sekunden, das ist 1 zu {real_ratio}.",
    "describe.dated": "Es waren {weight} Gramm in {seconds} Sekunden, das ist 1 zu {real_ratio}.",
    "dated.today": "Der letzte Bezug, den ich kenne, lief um {time} Uhr.",
    "dated.yesterday": "Der letzte Bezug, den ich kenne, lief gestern um {time} Uhr.",
    "dated.older": "Der letzte Bezug, den ich kenne, lief am {day}.{month}. um {time} Uhr.",
    # Raumklima
    "room.humid": "Ein Grund kann die feuchtere Luft sein: {humidity} statt {good_humidity} Prozent.",
    "room.dry": (
        "Ein Grund kann auch die trockenere Luft sein: {humidity} statt {good_humidity} Prozent."
    ),
    "room.warm": (
        "Im Raum war es wärmer, {room} statt {good_room} Grad, auch das kann mitspielen."
    ),
    "room.cool": (
        "Im Raum war es kälter, {room} statt {good_room} Grad, auch das kann mitspielen."
    ),
    "room.cold": "Im Raum waren es nur {room} Grad, lass die Maschine länger aufheizen.",
    "now.humid": (
        "Die Luft ist jetzt feuchter als bei diesem Bezug, {now} statt {then} Prozent. "
        "Läuft der nächste langsamer, mahle etwas gröber."
    ),
    "now.dry": (
        "Die Luft ist jetzt trockener als bei diesem Bezug, {now} statt {then} Prozent. "
        "Läuft der nächste schneller, mahle etwas feiner."
    ),
    "now.cool": (
        "Im Raum ist es kälter, {now} statt {then} Grad. Wärme Siebträger und Tasse gut vor."
    ),
    # Wiederholen
    "repeat": "Du wiederholst einen Bezug mit {beans}: {settings}.",
    "repeat.named": "Du wiederholst „{name}“ mit {beans}: {settings}.",
    "repeat.dose": "{dose} Gramm Kaffee",
    "repeat.yield": "{target} Gramm in der Tasse, also 1 zu {ratio}",
    "repeat.app": "Temperatur und Menge stellst du in der Roxy-App ein.",
    "show.repeat": "Wiederholen: {settings}",
    # Mühlen
    "grinder": "Mühle {id}",
    "beans_from": "{beans} aus {grinder}",
    "beans_from.named": "{beans} aus der Mühle {grinder}",
    "recipe.grind_on": "Mahlgrad {grind} an {grinder}",
    "recipe.grind_on.named": "Mahlgrad {grind} an der Mühle {grinder}",
    "show.no_shot_on": "Noch kein Bezug mit dieser Mühle",
    # Bohnen
    "beans": "Bohnen {id}",
    "recipe": (
        "Dein letzter guter Bezug mit {beans} lief mit {settings}. Stell alles wieder so ein."
    ),
    "recipe.grind": "Mahlgrad {grind}",
    "recipe.temp": "{temp} Grad",
    "recipe.ratio": "einem Brühverhältnis von 1 zu {ratio}",
    "show.recipe": "Zuletzt gut: {settings}",
    "show.recipe.grind": "Mahlgrad {grind}",
    "last_with": "Zuletzt mit {beans}: {text}",
    "no_shot_with": "Zu {beans} kenne ich noch keinen Bezug.",
    "show.no_shot_with": "Noch kein Bezug mit diesen Bohnen",
    "show.no_shot_profile": "Noch kein Bezug mit diesem Brühprofil",
    "other_beans": "Der letzte Bezug lief noch mit {beans}.",
    # Antworten ohne Vorschlag
    "ask_taste": (
        "Wie schmeckt er denn? Sag zum Beispiel „Kaffee zu sauer“, „Kaffee zu bitter“, "
        "„Kaffee schmeckt verbrannt“ oder „Kaffee zu dünn“."
    ),
    "new_beans": (
        "Alles klar, neue Bohnen. Die bisherigen merke ich mir. "
        "Sag mir gern, wie die neuen heißen, zum Beispiel „Die Bohnen heißen Brasil“."
    ),
    "beans_changed": "Alles klar, {beans} ist in der Mühle.",
    "beans_named": "Alles klar, die Bohnen in der Mühle heißen jetzt {beans}.",
    "beans_taken": (
        "{beans} gibt es schon. Zum Wechseln sag „Wechsle zu den Bohnen {beans}“."
    ),
    "beans_unknown": (
        "Bohnen mit dem Namen {said} kenne ich nicht. Gespeichert sind {beans}. "
        "Für neue sag „Neue Bohnen namens {said}“."
    ),
    "beans_current": "In der Mühle ist {beans}.",
    "not_ready": "Die Roxy ist in Home Assistant gerade nicht bereit.",
    "failed": "Das hat leider nicht geklappt. Mehr dazu steht im Protokoll von Home Assistant.",
}

_EN = {
    "decimal": ".",
    "and": "and",
    "good": "Great, I will remember this shot as a reference.",
    "good.no_data": "Great!",
    "no_shot": "I have not seen a shot yet.",
    "incomplete": "I missed part of the last shot.",
    "not_espresso": "At 1 to {ratio} that was not an espresso.",
    "stuck": "The last suggestions did not help, so it is often the beans.",
    "as_good.flow": "At {bar} bar the pressure was the same as in your last good shot.",
    "as_good.pressure": "It ran as fast as your last good shot.",
    "last_good_settings": "Your last good shot used other settings.",
    "last_good_drift.flow.finer": (
        "Your last good shot had {good_bar} bar, this one only {bar}. "
        "That usually means the beans are ageing."
    ),
    "last_good_drift.flow": "Your last good shot had {good_bar} bar, this one {bar}.",
    "last_good_drift.pressure": (
        "Your last good shot ran at {good_flow} millilitres per second, this one at {flow}."
    ),
    "cold": "At {brew_temp} degrees the water was much colder than the target.",
    "hot": "At {brew_temp} degrees the water was much hotter than the target.",
    "stopped_early": "Only {weight} of {target} grams came out.",
    "channel": (
        "The pressure suddenly dropped by {drop} bar. "
        "The water probably found a channel through the coffee."
    ),
    "grind.flow.too_coarse": (
        "The pressure was only {bar} bar, {good_from} to 9 is good. The grind is too coarse."
    ),
    "grind.flow.soft": "At {bar} bar the pressure was a bit low, {good_from} to 9 is good.",
    "grind.flow.fits": "The grind is right: {bar} bar, {good_from} to 9 is good.",
    "grind.flow.high": "At {bar} bar the pressure was at the upper end, {good_from} to 9 is good.",
    "grind.flow.too_fine": (
        "The pressure was {bar} bar, {good_from} to 9 is good. The grind is too fine."
    ),
    "grind.limit": "The machine had to reduce the flow at {bar} bar. The grind is too fine.",
    "grind.pressure.too_coarse": (
        "At {flow} millilitres per second the espresso ran too fast. The grind is too coarse."
    ),
    "grind.pressure.fits": (
        "The grind is right: {flow} millilitres per second, {flow_from} to {flow_to} is good."
    ),
    "grind.pressure.too_fine": (
        "At {flow} millilitres per second the espresso ran too slowly. The grind is too fine."
    ),
    "ratio": "The brew ratio was 1 to {ratio}.",
    "long": "At 1 to {ratio} the espresso was already long.",
    "thin": "At 1 to {ratio} there is a lot of water in the cup.",
    "dense": "At 1 to {ratio} the espresso is very concentrated.",
    "dark": "Dark beans release bitter compounds easily.",
    "burnt": "A burnt taste mostly comes from a dark roast and hot water.",
    "already_cool": "At {temp} degrees the temperature is already low.",
    "not_overextracted.flow": "At {bar} bar the pressure was low, so it is hardly the grind.",
    "not_overextracted.pressure": (
        "It ran too fast to be bitter. The water probably found a channel through the coffee."
    ),
    "uneven": "This taste is often caused by water running unevenly through the coffee.",
    "data_fits": "The readings do not explain the taste.",
    "suggest": "My suggestion: {changes}.",
    "rule_of_thumb": "As a rule of thumb: {changes}.",
    "otherwise": "If that does not help: {changes}.",
    "do.finer": "grind finer, {after} instead of {before}",
    "do.finer.mild": "grind a tiny bit finer",
    "do.finer.normal": "grind one step finer",
    "do.finer.strong": "grind two steps finer",
    "do.coarser": "grind coarser, {after} instead of {before}",
    "do.coarser.mild": "grind a tiny bit coarser",
    "do.coarser.normal": "grind one step coarser",
    "do.coarser.strong": "grind two steps coarser",
    "do.yield": (
        "change the brew ratio from 1 to {ratio_before} to 1 to {ratio_after}, "
        "so {after} instead of {before} grams"
    ),
    "do.more_yield.normal": "use a higher brew ratio, so more water",
    "do.less_yield.normal": "use a lower brew ratio, so less water",
    "do.temp": "change the temperature from {before} to {after} degrees",
    "do.hotter.normal": "raise the temperature by 2 degrees",
    "do.cooler.normal": "lower the temperature by 2 degrees",
    "do.more_coffee": "use half a gram more coffee",
    "do.less_coffee": "use half a gram less coffee",
    "do.dilute": "add 10 to 15 grams of hot water to the espresso",
    "do.full_shot": "let the shot run to the end once",
    "do.flush": "run some water without coffee and then repeat the shot unchanged",
    "do.puck": "distribute the coffee more evenly and tamp it level",
    "do.clean": "clean the basket, portafilter and shower screen",
    "do.beans": "try other or fresher beans",
    "do.weigh": "weigh the coffee and the drink once",
    "do.water": "try different water once",
    "why.finer": "A finer grind usually brings out more sweetness.",
    "why.finer.watery": "A finer grind makes it stronger.",
    "why.finer.flat": "A finer grind makes it stronger.",
    "why.finer.sour_and_watery": "A finer grind makes it stronger and sweeter.",
    "why.coarser": "With a coarser grind the water runs through more evenly.",
    "why.coarser.bitter": "A coarser grind makes it milder.",
    "why.coarser.burnt": "A coarser grind makes it milder.",
    "why.coarser.strong": "A coarser grind makes it milder.",
    "why.more_yield": "A little more water makes it milder and brings out more sweetness.",
    "why.more_yield.strong": "A little more water makes it milder.",
    "why.less_yield": "Less water makes it stronger.",
    "why.less_yield.bitter": "Less water also dissolves less bitterness.",
    "why.less_yield.dry": "Less water also dissolves less bitterness.",
    "why.less_yield.burnt": "A shorter shot takes fewer smoky notes along.",
    "why.hotter": "Hotter water usually brings out more sweetness.",
    "why.cooler": "Cooler water dissolves less bitterness.",
    "why.cooler.burnt": "Cooler water dissolves fewer roast compounds.",
    "why.more_coffee": "More coffee slows the water down and makes it stronger.",
    "why.less_coffee": "Less coffee makes it milder.",
    "why.dilute": "If it tastes good then, it was only too strong.",
    "why.puck": "Then the water gets through equally well everywhere.",
    "why.clean": "Old coffee oils taste rancid and burnt.",
    "why.beans": "They taste best about one to eight weeks after roasting.",
    "why.beans.burnt": "Very dark roasts always taste a little burnt.",
    "why.weigh": "The machine only estimates the weight.",
    "why.water": "A salty taste often comes from the water.",
    "hint.app": "You can do that in the Roxy app, first turn on “Release for Roxy app”.",
    "hint.grinder": "Throw away the first 3 to 5 grams after adjusting the grinder.",
    "hint.if_good": "If you like it, leave everything as it is.",
    "hint.ask": "If you do not like it, say for example “coffee too sour”.",
    "show.good": "Keep it like this",
    "show.incomplete": "Shot incomplete",
    "show.not_espresso": "Not an espresso",
    "show.as_good": "Like your last good shot",
    "show.last_good_drift": "Unlike your last good shot",
    "show.grind.too_coarse": "Grind too coarse",
    "show.grind.soft": "Grind a bit coarse",
    "show.grind.fits": "Grind is right",
    "show.grind.too_fine": "Grind too fine",
    "show.to": "to",
    "show.finer": "Grind finer: {before} → {after}",
    "show.coarser": "Grind coarser: {before} → {after}",
    "show.yield": "Brew ratio 1:{ratio_before} → 1:{ratio_after}",
    "show.more_yield.normal": "More water",
    "show.less_yield.normal": "Less water",
    "show.temp": "Temperature {before} → {after} °C",
    "show.hotter.normal": "Temperature 2 °C higher",
    "show.cooler.normal": "Temperature 2 °C lower",
    "show.more_coffee": "0.5 g more coffee",
    "show.less_coffee": "0.5 g less coffee",
    "show.dilute": "Add some hot water",
    "show.full_shot": "Let it run to the end",
    "show.flush": "Flush and repeat",
    "show.puck": "Distribute the coffee more evenly",
    "show.clean": "Clean basket and portafilter",
    "show.beans": "Try other beans",
    "show.weigh": "Weigh coffee and drink",
    "show.water": "Try different water",
    "describe": "The last shot: {weight} grams in {seconds} seconds, that is 1 to {real_ratio}.",
    "describe.dated": "It was {weight} grams in {seconds} seconds, that is 1 to {real_ratio}.",
    "dated.today": "The last shot I know of was at {time}.",
    "dated.yesterday": "The last shot I know of was yesterday at {time}.",
    "dated.older": "The last shot I know of was on {day} {month_name} at {time}.",
    "room.humid": "The more humid air may be a reason: {humidity} instead of {good_humidity} percent.",
    "room.dry": "The drier air may also be a reason: {humidity} instead of {good_humidity} percent.",
    "room.warm": (
        "The room was warmer, {room} instead of {good_room} degrees, that can play a part too."
    ),
    "room.cool": (
        "The room was colder, {room} instead of {good_room} degrees, that can play a part too."
    ),
    "room.cold": "The room was only {room} degrees, let the machine heat up for longer.",
    "now.humid": (
        "The air is now more humid than for this shot, {now} instead of {then} percent. "
        "If the next one runs slower, grind a little coarser."
    ),
    "now.dry": (
        "The air is now drier than for this shot, {now} instead of {then} percent. "
        "If the next one runs faster, grind a little finer."
    ),
    "now.cool": (
        "The room is colder, {now} instead of {then} degrees. "
        "Warm up the portafilter and the cup well."
    ),
    "repeat": "You are repeating a shot with {beans}: {settings}.",
    "repeat.named": "You are repeating “{name}” with {beans}: {settings}.",
    "repeat.dose": "{dose} grams of coffee",
    "repeat.yield": "{target} grams in the cup, that is 1 to {ratio}",
    "repeat.app": "You set the temperature and the amount in the Roxy app.",
    "show.repeat": "Repeat: {settings}",
    "grinder": "Grinder {id}",
    "beans_from": "{beans} from {grinder}",
    "beans_from.named": "{beans} from the grinder {grinder}",
    "recipe.grind_on": "grind setting {grind} on {grinder}",
    "recipe.grind_on.named": "grind setting {grind} on the grinder {grinder}",
    "show.no_shot_on": "No shot with this grinder yet",
    "beans": "Beans {id}",
    "recipe": "Your last good shot with {beans} used {settings}. Go back to these settings.",
    "recipe.grind": "grind setting {grind}",
    "recipe.temp": "{temp} degrees",
    "recipe.ratio": "a brew ratio of 1 to {ratio}",
    "show.recipe": "Last good: {settings}",
    "show.recipe.grind": "grind {grind}",
    "last_with": "Last time with {beans}: {text}",
    "no_shot_with": "I have not seen a shot with {beans} yet.",
    "show.no_shot_with": "No shot with these beans yet",
    "show.no_shot_profile": "No shot with this brew profile yet",
    "other_beans": "The last shot still used {beans}.",
    "ask_taste": (
        "What does it taste like? Say for example “coffee too sour”, “coffee too bitter”, "
        "“coffee tastes burnt” or “coffee too weak”."
    ),
    "new_beans": (
        "All right, new beans. I will remember the old ones. "
        "You can tell me the name, for example “the beans are called Brasil”."
    ),
    "beans_changed": "All right, {beans} is in the grinder.",
    "beans_named": "All right, the beans in the grinder are now called {beans}.",
    "beans_taken": "{beans} already exists. To change, say “switch the beans to {beans}”.",
    "beans_unknown": (
        "I do not know any beans called {said}. I remember {beans}. "
        "For new ones, say “new beans called {said}”."
    ),
    "beans_current": "{beans} is in the grinder.",
    "not_ready": "The Roxy is not ready in Home Assistant right now.",
    "failed": "Sorry, that did not work. The Home Assistant log has more details.",
}


def say(key: str, language: str, **values: object) -> str:
    """Fester Satz ohne Messwerte."""
    return _words(language)[key].format(**values)


def listed(parts: list[str], language: str) -> str:
    """„Brasil, Kenia und Peru“"""
    *first, last = parts
    return f"{', '.join(first)} {_words(language)['and']} {last}" if first else last


def tell(advice: Advice, brew: Brew | None, taste: Taste, language: str) -> str:
    """Antwort auf eine Rückmeldung zum Geschmack."""
    text = _Text(advice, brew, language)
    if advice.reason is Reason.GOOD:
        return text.say(advice.reason if text.has_data else "good.no_data")

    change = advice.primary
    sentences = [text.finding, *text.room]
    intro = "rule_of_thumb" if advice.reason in _NO_DATA else "suggest"
    sentences.append(text.say(intro, changes=text.changes(advice.changes)))
    if advice.reason not in (Reason.LAST_GOOD_SETTINGS, Reason.LAST_GOOD_DRIFT):
        sentences.append(text.find(f"why.{change.lever}.{taste}", f"why.{change.lever}"))
    if change.lever in _IN_THE_APP:
        sentences.append(text.say("hint.app"))
    if change.lever in _AT_THE_GRINDER:
        sentences.append(text.say("hint.grinder"))
    if advice.alternative is not None:
        sentences.append(text.say("otherwise", changes=text.changes((advice.alternative,))))
    return " ".join(filter(None, sentences))


def unrated(advice: Advice, brew: Brew, language: str, *, ask: bool = True) -> str:
    """Einschätzung nach einem Bezug, zu dem es noch keine Rückmeldung gibt.

    Ohne `ask` fehlt die Bitte um eine Rückmeldung, weil sie einen anderen Bezug träfe.
    """
    text = _Text(advice, brew, language)
    if advice.primary is None:
        sentences, hint = [text.finding, *text.room], "hint.ask"
    else:
        suggestion = text.say("suggest", changes=text.changes(advice.changes))
        sentences, hint = [text.finding, *text.room, suggestion], "hint.if_good"
    return " ".join([*sentences, text.say(hint)] if ask else sentences)


@dataclass(frozen=True)
class Mill:
    """Name einer Mühle. Eine ohne eigenen Namen heißt „Mühle 1“."""

    name: str
    named: bool

    def say(self, key: str, language: str, **values: object) -> str:
        return say(f"{key}.named" if self.named else key, language, grinder=self.name, **values)


def recipe(good: Brew, beans: str, language: str, mill: Mill | None = None) -> str:
    """Einstellungen, mit denen diese Bohnen zuletzt gut geschmeckt haben.

    `mill` nur, wenn es mehrere Mühlen gibt.
    """
    text = _Text(Advice(Reason.GOOD), good, language)
    settings = [*text.grind(mill), text.say("recipe.temp"), text.say("recipe.ratio")]
    return text.say("recipe", beans=beans, settings=listed(settings, language))


def recipe_headline(good: Brew, language: str) -> str:
    return say("show.recipe", language, settings=_shown_settings(good, language))


def repeat(
    brew: Brew, name: str | None, beans: str, language: str, mill: Mill | None = None
) -> str:
    """Alles, was man einstellen muss, um einen Bezug zu wiederholen."""
    text = _Text(Advice(Reason.GOOD), brew, language)
    settings = [
        *text.grind(mill),
        text.say("repeat.dose"),
        text.say("recipe.temp"),
        text.say("repeat.yield"),
    ]
    key = "repeat.named" if name else "repeat"
    intro = say(key, language, name=name, beans=beans, settings=listed(settings, language))
    return f"{intro} {text.say('repeat.app')}"


def repeat_headline(brew: Brew, language: str) -> str:
    return say("show.repeat", language, settings=_shown_settings(brew, language))


def _shown_settings(brew: Brew, language: str) -> str:
    text = _Text(Advice(Reason.GOOD), brew, language)
    grind = [text.say("show.recipe.grind")] if brew.grind is not None else []
    return " · ".join([*grind, f"{text.value('temp')} °C", f"1:{text.value('ratio')}"])


def room_now(now: Room, then: Room, language: str) -> str:
    """Was am Raum jetzt anders ist als bei einem früheren Bezug; leer, wenn nichts zählt."""
    humidity, temp = room_shift(now, then)
    sentences = []
    if humidity:
        sentences.append(
            say("now.humid" if humidity > 0 else "now.dry", language,
                now=_whole(now.humidity), then=_whole(then.humidity))
        )
    if temp < 0:
        sentences.append(
            say("now.cool", language, now=_whole(now.temp_c), then=_whole(then.temp_c))
        )
    return " ".join(sentences)


def headline(advice: Advice, brew: Brew | None, language: str) -> str:
    """Kurzfassung für die Anzeige."""
    text = _Text(advice, brew, language)
    if advice.changes:
        shown = ", ".join(text.change("show", change) for change in advice.changes)
        return shown[0].upper() + shown[1:]
    if advice.reason is Reason.GRIND:
        return text.say(f"show.grind.{brew.grind_verdict}")
    return text.say(f"show.{advice.reason}")


def describe(brew: Brew, language: str, *, dated: bool = False) -> str:
    """Eckdaten des letzten Bezugs; `dated`, wenn davor schon steht, wann er lief."""
    key = "describe.dated" if dated else "describe"
    return _Text(Advice(Reason.GRIND), brew, language).say(key)


def dated(when: datetime, now: datetime, language: str) -> str:
    """Hinweis, dass der letzte bekannte Bezug schon länger her ist (beides Ortszeit)."""
    days = (now.date() - when.date()) // timedelta(days=1)
    key = {0: "today", 1: "yesterday"}.get(days, "older")
    return say(
        f"dated.{key}",
        language,
        time=f"{when.hour}:{when.minute:02}",
        day=when.day,
        month=when.month,
        month_name=_MONTHS[when.month - 1],
    )


_MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


def _words(language: str) -> dict[str, str]:
    return _DE if language.lower().startswith("de") else _EN


class _Text:
    """Setzt Messwerte in die Sätze einer Sprache ein."""

    def __init__(self, advice: Advice, brew: Brew | None, language: str) -> None:
        self._advice = advice
        self._brew = brew
        self._language = language
        self._words = _words(language)
        self._values = self._measured()

    @property
    def has_data(self) -> bool:
        return self._brew is not None and self._brew.unusable is None

    @property
    def finding(self) -> str:
        """Der Befund, möglichst mit dem Messwert, der ihn belegt."""
        reason, brew = self._advice.reason, self._brew
        if brew is None:
            return self.say(reason)
        profile = "pressure" if brew.pressure_profile else "flow"
        if reason is Reason.GRIND:
            verdict = brew.grind_verdict
            if verdict is Grind.FITS and brew.high_pressure:
                return self.say("grind.flow.high")
            return self.find(f"grind.{brew.metrics.control}", f"grind.{profile}.{verdict}")
        lever = self._advice.primary and self._advice.primary.lever
        return self.find(f"{reason}.{profile}.{lever}", f"{reason}.{profile}", reason)

    def say(self, key: str, **values: str) -> str:
        return self._words[key].format(**self._values, **values)

    def find(self, *keys: str) -> str:
        """Der erste vorhandene Text; leer, wenn es keinen gibt."""
        return next((self.say(key) for key in keys if key in self._words), "")

    @property
    def room(self) -> list[str]:
        """Was das Raumklima zum Befund beiträgt."""
        reason, brew, good = self._advice.reason, self._brew, self._advice.last_good
        if brew is None:
            return []
        if reason is Reason.COLD:
            cold = brew.room.temp_c is not None and brew.room.temp_c < COLD_ROOM_C
            return [self.say("room.cold")] if cold else []
        if reason is not Reason.LAST_GOOD_DRIFT or good is None:
            return []
        humidity, temp = room_shift(brew.room, good.room)
        sentences = []
        if humidity_explains(brew, good):
            sentences.append(self.say("room.humid" if humidity > 0 else "room.dry"))
        if temp:
            sentences.append(self.say("room.warm" if temp > 0 else "room.cool"))
        return sentences

    def grind(self, mill: Mill | None) -> list[str]:
        """Der Mahlgrad, falls bekannt; mit mehreren Mühlen auch, an welcher."""
        if self._brew.grind is None:
            return []
        if mill is None:
            return [self.say("recipe.grind")]
        return [mill.say("recipe.grind_on", self._language, grind=self.value("grind"))]

    def value(self, name: str) -> str:
        return self._values[name]

    def changes(self, changes: tuple[Change, ...]) -> str:
        *first, last = (self.change("do", change) for change in changes)
        return f"{', '.join(first)}, {self._words['and']} {last}" if first else last

    def change(self, kind: str, change: Change) -> str:
        lever = change.lever
        if change.before is None:
            size = change.size.name.lower()
            return self.find(f"{kind}.{lever}.{size}", f"do.{lever}.{size}", f"{kind}.{lever}")
        if lever in (Lever.MORE_YIELD, Lever.LESS_YIELD):
            dose = self._brew.setup.dose_g
            return self._words[f"{kind}.yield"].format(
                before=self._whole(change.before),
                after=self._whole(change.after),
                ratio_before=self._number(change.before / dose),
                ratio_after=self._number(change.after / dose),
            )
        name = "temp" if lever in (Lever.HOTTER, Lever.COOLER) else lever
        return self._words[f"{kind}.{name}"].format(
            before=self._number(change.before, 2), after=self._number(change.after, 2)
        )

    def _measured(self) -> dict[str, str]:
        if (brew := self._brew) is None:
            return {}
        m, window = brew.metrics, brew.window
        last_good = self._advice.last_good or brew
        good = last_good.metrics
        return {
            "bar": self._number(m.pressure_bar),
            "good_bar": self._number(good.pressure_bar),
            "good_from": self._number(window.pressure[1]),
            "flow": self._number(m.flow_ml_s),
            "good_flow": self._number(good.flow_ml_s),
            "flow_from": self._number(window.flow[0]),
            "flow_to": self._number(window.flow[1]),
            "drop": self._number(m.pressure_drop_bar),
            "grind": "" if brew.grind is None else self._number(brew.grind, 2),
            "ratio": self._number(brew.ratio),
            "real_ratio": self._number(m.weight_g / brew.setup.dose_g),
            "weight": self._whole(m.weight_g),
            "target": self._whole(m.target_weight_g),
            "seconds": self._whole(m.duration_s),
            "temp": self._number(m.target_temp_c),
            "brew_temp": self._whole(m.brew_temp_c),
            "dose": self._number(brew.setup.dose_g),
            "room": _whole(brew.room.temp_c),
            "good_room": _whole(last_good.room.temp_c),
            "humidity": _whole(brew.room.humidity),
            "good_humidity": _whole(last_good.room.humidity),
        }

    def _number(self, value: float, digits: int = 1) -> str:
        text = f"{value:.{digits}f}"
        return text.rstrip("0").rstrip(".").replace(".", self._words["decimal"])

    @staticmethod
    def _whole(value: float) -> str:
        return _whole(value)


def _whole(value: float | None) -> str:
    return "" if value is None else str(floor(value + 0.5))
