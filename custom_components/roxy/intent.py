"""Zugang für KI-Agenten: Ein Sprachmodell in Assist kann denselben Barista fragen.

Bei ihm landet, was keiner der festen Sätze aus voice.py trifft. Es sucht nur den passenden
Geschmack heraus, den Rat geben weiterhin die Regeln.
"""

from __future__ import annotations

import voluptuous as vol

from homeassistant.core import HomeAssistant
from homeassistant.helpers import intent

from .advice import Strength, Taste
from .barista import async_current_barista
from .phrases import say


async def async_setup_intents(hass: HomeAssistant) -> None:
    """Ruft HA auf, sobald Assist läuft. Bis HA 2026.7 ist der Intent damit schon ein Werkzeug."""
    intent.async_register(hass, CoffeeFeedbackHandler())


class CoffeeFeedbackHandler(intent.IntentHandler):
    """Rückmeldung zum letzten Bezug annehmen, ohne Geschmack nur Auskunft geben."""

    intent_type = "RoxyCoffeeFeedback"
    # Die Beschreibungen liest das Sprachmodell.
    description = (
        "Use this when the user says how the coffee or espresso from their Roxy espresso machine "
        "tasted, or asks how to improve it or how the last shot went. It remembers the feedback "
        "and returns advice on grind size and brewing profile, based on the measurements of the "
        "last shot. It does not change any setting: the user has to do that in the Roxy app or at "
        "the grinder."
    )
    slot_schema = {
        vol.Optional(
            "taste",
            description=(
                "How it tasted. 'watery' means too weak, 'strong' too strong, 'dry' a furry or "
                "puckering mouthfeel, 'flat' strong enough but dull. Leave it out if the user did "
                "not say how it tasted."
            ),
        ): vol.In([taste.value for taste in Taste]),
        vol.Optional("intensity", description="How much the taste bothers the user."): vol.In(
            [strength.name.lower() for strength in Strength]
        ),
    }

    async def async_handle(self, intent_obj: intent.Intent) -> intent.IntentResponse:
        """Dieselbe Antwort wie auf einen festen Satz."""
        slots = self.async_validate_slots(intent_obj.slots)
        language = intent_obj.language
        if (barista := async_current_barista(intent_obj.hass)) is None:
            text = say("not_ready", language)
        elif "taste" in slots:
            intensity = slots["intensity"]["value"] if "intensity" in slots else "normal"
            barista.async_rate(Taste(slots["taste"]["value"]), Strength[intensity.upper()])
            text = barista.answer(language)
        else:
            text = barista.review(language)
        response = intent_obj.create_response()
        response.response_type = intent.IntentResponseType.QUERY_ANSWER
        response.async_set_speech(text)
        return response
