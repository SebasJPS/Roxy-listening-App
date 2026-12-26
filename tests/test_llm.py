"""Sprachmodelle: das Werkzeug, mit dem ein KI-Agent in Assist denselben Barista fragt."""

from __future__ import annotations

from dataclasses import fields
from types import SimpleNamespace
from typing import Any

import pytest
import voluptuous as vol
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import llm
from homeassistant.setup import async_setup_component

from custom_components.roxy.advice import Strength, Taste
from custom_components.roxy.barista import Barista

from .common import REPLAY, advance


@pytest.fixture
async def barista(hass: HomeAssistant, roxy: SimpleNamespace) -> Barista:
    """Eingerichtete Roxy mit einem Bezug, dazu Assist."""
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    for line in REPLAY:
        roxy.clients[-1].send(line)
    await advance(hass, 5)
    return roxy.entry.runtime_data.barista


async def _api(hass: HomeAssistant, language: str = "de") -> llm.APIInstance:
    """Die Werkzeuge, wie sie auch ein KI-Agent bekommt."""
    given = {
        "platform": "test",
        "context": Context(),
        "user_prompt": "…",  # nur in älteren HA-Versionen
        "language": language,
        "assistant": "conversation",
        "device_id": None,
    }
    known = {field.name for field in fields(llm.LLMContext)}
    context = llm.LLMContext(**{key: value for key, value in given.items() if key in known})
    return await llm.async_get_api(hass, llm.LLM_API_ASSIST, context)


def _tool(api: llm.APIInstance) -> llm.Tool:
    (tool,) = [tool for tool in api.tools if "roxy" in tool.name.lower()]
    return tool


async def _ask(hass: HomeAssistant, language: str = "de", **args: Any) -> str:
    api = await _api(hass, language)
    result = await api.async_call_tool(llm.ToolInput(_tool(api).name, args))
    data = result if isinstance(result, dict) else result.data
    return data["speech"]["plain"]["speech"]


async def test_taste_from_a_language_model(hass: HomeAssistant, barista: Barista) -> None:
    answer = await _ask(hass, taste="sour")
    assert "das Brühverhältnis von 1 zu 1,7 auf 1 zu 1,9 stellen" in answer
    assert (barista.taste, barista.strength) == (Taste.SOUR, Strength.NORMAL)

    await _ask(hass, taste="bitter", intensity="mild")
    assert (barista.taste, barista.strength) == (Taste.BITTER, Strength.MILD)


async def test_question_without_taste(hass: HomeAssistant, barista: Barista) -> None:
    assert "29 Gramm" in await _ask(hass)
    assert barista.taste is None


async def test_language_of_the_request(hass: HomeAssistant, barista: Barista) -> None:
    assert (await _ask(hass, "en", taste="sour")).startswith("The grind is right")


async def test_model_can_only_pick_known_tastes(hass: HomeAssistant, barista: Barista) -> None:
    tool = _tool(await _api(hass))
    for taste in Taste:
        tool.parameters({"taste": taste.value})
    with pytest.raises(vol.Invalid):
        tool.parameters({"taste": "yummy"})


async def test_machine_not_ready(
    hass: HomeAssistant, roxy: SimpleNamespace, barista: Barista
) -> None:
    assert await hass.config_entries.async_unload(roxy.entry.entry_id)
    assert await _ask(hass, taste="sour") == "Die Roxy ist in Home Assistant gerade nicht bereit."
