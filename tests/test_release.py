"""Freigabe für die Roxy-App: Sie bleibt, bis jemand sie beendet, auch über einen Neustart."""

from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util

from .common import advance, mock_restore_cache, setup_integration

RELEASE = "switch.roxy_espresso_release_for_roxy_app"


async def _turn(hass: HomeAssistant, on: bool) -> None:
    await hass.services.async_call(
        "switch", f"turn_{'on' if on else 'off'}", {"entity_id": RELEASE}, blocking=True
    )
    await hass.async_block_till_done()


async def _reload(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    assert await hass.config_entries.async_reload(roxy.entry.entry_id)
    await hass.async_block_till_done()


async def test_stays_on_by_default(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _turn(hass, True)
    await advance(hass, 24 * 3600)
    state = hass.states.get(RELEASE)
    assert (state.state, state.attributes["resume_at"]) == ("on", None)
    assert len(roxy.clients) == 1


async def test_survives_a_reload(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    """Home Assistant darf der App die Maschine nicht wegnehmen, nur weil es neu startet."""
    await _turn(hass, True)
    await _reload(hass, roxy)
    assert hass.states.get(RELEASE).state == "on"
    assert hass.states.get("sensor.roxy_espresso_connection_status").state == "paused"
    assert len(roxy.clients) == 1
    await _turn(hass, False)
    assert len(roxy.clients) == 2


async def test_stays_off_after_a_reload(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    await _turn(hass, True)
    await _turn(hass, False)
    await _reload(hass, roxy)
    assert hass.states.get(RELEASE).state == "off"
    assert roxy.clients[-1].is_connected


async def test_reload_keeps_the_deadline(hass: HomeAssistant, roxy: SimpleNamespace) -> None:
    hass.config_entries.async_update_entry(roxy.entry, options={"pause_minutes": 10})
    await _turn(hass, True)
    until = hass.states.get(RELEASE).attributes["resume_at"]
    assert datetime.fromisoformat(until) - dt_util.utcnow() > timedelta(minutes=9)
    await _reload(hass, roxy)
    state = hass.states.get(RELEASE)
    assert (state.state, state.attributes["resume_at"]) == ("on", until)
    await advance(hass, 9 * 60)
    assert hass.states.get(RELEASE).state == "on"
    await advance(hass, 10 * 60 + 1)
    assert hass.states.get(RELEASE).state == "off"
    assert len(roxy.clients) == 2


@pytest.mark.parametrize(
    ("minutes", "expected"), [(None, "on"), (5, "on"), (-5, "off")], ids=str
)
async def test_after_a_restart(hass: HomeAssistant, minutes: int | None, expected: str) -> None:
    """Lief die Frist ab, während Home Assistant aus war, verbindet es sich gleich."""
    until = minutes and (dt_util.utcnow() + timedelta(minutes=minutes)).isoformat()
    mock_restore_cache(hass, [State(RELEASE, "on", {"resume_at": until})])
    entry, clients, patches = await setup_integration(hass)
    assert hass.states.get(RELEASE).state == expected
    assert len(clients) == (expected == "off")
    assert await hass.config_entries.async_unload(entry.entry_id)
    for p in patches:
        p.stop()
