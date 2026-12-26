"""Werkzeug für KI-Agenten. Seit HA 2026.8 reicht ein Intent allein dafür nicht mehr."""

from __future__ import annotations

from homeassistant.components.llm import LLMTools
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.llm import (
    LLM_API_ASSIST,
    IntentTool,
    LLMContext,
    ToolAnnotations,
)

from .const import DOMAIN
from .intent import CoffeeFeedbackHandler


@callback
def async_get_tools(hass: HomeAssistant, llm_context: LLMContext, api_id: str) -> LLMTools | None:
    """Den Barista anbieten, wenn der Agent Geräte steuern darf."""
    if api_id != LLM_API_ASSIST:
        return None
    tool = IntentTool(
        f"{DOMAIN}__coffee_feedback",
        CoffeeFeedbackHandler(),
        title="Coffee feedback",
        integration=DOMAIN,
        # Merkt sich höchstens eine Rückmeldung, an der Maschine ändert sich nichts.
        annotations=ToolAnnotations(destructive=False, idempotent=True, open_world=False),
    )
    return LLMTools(tools=[tool])
