"""Schnittstelle der Barista-Karte (WebSocket).

Die Karte abonniert `roxy/subscribe` und bekommt fünf Arten von Nachrichten: `machine`, `barista`,
`scale`, `room` und während eines Bezugs `live`. Alles andere sind Befehle, ihr Ergebnis kommt über das Abo zurück.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Any

import voluptuous as vol

from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.websocket_api import ActiveConnection
from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .advice import MAX_PRESSURE_BAR, Roast, Strength, Taste
from .barista import Barista, NameTaken, Shot, async_current_barista
from .bookoo import shown
from .const import DOMAIN, MAX_GRIND
from .coordinator import RoxyCoordinator

LIVE_VALUES = {
    "time_s": "t", "pressure": "pressure", "flow": "flow", "weight": "weight",
    "temp": "temp", "temp_target": "temp_target",
}

_ROAST = vol.Any(None, vol.In([roast.value for roast in Roast]))


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    for command in _COMMANDS:
        websocket_api.async_register_command(hass, command)


def _coordinator(hass: HomeAssistant, entry_id: str | None) -> RoxyCoordinator | None:
    """Die gewünschte Maschine, sonst die, die zuletzt Kaffee gemacht hat."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    current = async_current_barista(hass)
    for entry in entries:
        if entry.entry_id == entry_id or (
            entry_id is None and entry.runtime_data.barista is current
        ):
            return entry.runtime_data
    return None


def _may(
    hass: HomeAssistant, connection: ActiveConnection, coordinator: RoxyCoordinator, policy: str
) -> bool:
    """Es gilt, was der Benutzer mit dem Auswahlfeld „Geschmack“ darf."""
    entity_id = er.async_get(hass).async_get_entity_id(
        "select", DOMAIN, f"{coordinator.address}_taste"
    )
    permissions = connection.user.permissions
    return entity_id is not None and permissions.check_entity(entity_id, policy)


# ---------------------------------------------------------------------- Abo


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/subscribe",
        vol.Optional("entry_id"): str,
        vol.Required("language"): str,
    }
)
@callback
def _subscribe(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    feed = _Feed(hass, connection, msg)
    connection.subscriptions[msg["id"]] = feed.async_close
    connection.send_result(msg["id"])
    feed.async_open()


class _Feed:
    """Hält eine Karte auf dem Laufenden, auch über das Neuladen der Integration hinweg."""

    def __init__(
        self, hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
    ) -> None:
        self._hass = hass
        self._connection = connection
        self._id: int = msg["id"]
        self._entry_id: str | None = msg.get("entry_id")
        self._language: str = msg["language"]
        self._coordinator: RoxyCoordinator | None = None
        self._detach: list[CALLBACK_TYPE] = []
        self._unsub: CALLBACK_TYPE | None = None
        self._machine: dict[str, Any] | None = None
        self._sent = 0  # so viele Messpunkte des laufenden Bezugs kennt die Karte
        self._last_time = 0.0

    @callback
    def async_open(self) -> None:
        self._unsub = async_dispatcher_connect(
            self._hass, SIGNAL_CONFIG_ENTRY_CHANGED, self._on_entry
        )
        self._attach()

    @callback
    def async_close(self) -> None:
        if self._unsub is not None:
            self._unsub()
        self._release()

    @callback
    def _on_entry(self, change: ConfigEntryChange, entry: ConfigEntry) -> None:
        """Integration geladen, entladen oder entfernt."""
        if entry.domain != DOMAIN:
            return
        known = self._coordinator
        if known is None and entry.state is ConfigEntryState.LOADED:
            self._attach()
        elif known is not None and known.entry is entry and (
            change is ConfigEntryChange.REMOVED or entry.state is not ConfigEntryState.LOADED
        ):
            self._release()
            self._attach()

    def _attach(self) -> None:
        coordinator = self._coordinator = _coordinator(self._hass, self._entry_id)
        if coordinator is None or not _may(
            self._hass, self._connection, coordinator, POLICY_READ
        ):
            self._coordinator = None
            self._send("not_ready")
            return
        self._machine, self._sent = None, 0
        self._detach = [
            coordinator.async_add_listener(self._on_machine),
            coordinator.barista.async_add_listener(self._on_barista),
            coordinator.barista.room.async_add_listener(self._on_room),
        ]
        self._on_barista()
        self._on_machine()
        self._on_room()
        if coordinator.scale is not None:
            self._detach.append(coordinator.scale.async_add_listener(self._on_scale))
        # Auch ohne Waage: Die Karte zeigt sonst weiter die Waage der vorigen Maschine.
        self._on_scale()

    def _release(self) -> None:
        self._coordinator = None
        for detach in self._detach:
            detach()
        self._detach = []

    def _send(self, kind: str, **data: Any) -> None:
        self._connection.send_event(self._id, {"type": kind, **data})

    @callback
    def _on_barista(self) -> None:
        coordinator = self._coordinator
        self._send(
            "barista",
            entry_id=coordinator.entry.entry_id,
            may_change=_may(self._hass, self._connection, coordinator, POLICY_CONTROL),
            **_describe(coordinator.barista, self._language),
        )

    @callback
    def _on_machine(self) -> None:
        coordinator = self._coordinator
        state = coordinator.state
        machine = {
            "connected": coordinator.connected,
            "paused": coordinator.paused,
            "resume_at": (until := coordinator.paused_until) and until.isoformat(),
            "status": coordinator.connection.status,
            "hint": coordinator.connection_text(self._language),
            "ready": coordinator.ready,
            "brewing": state.brewing,
            "heater": state.temp_heater and round(state.temp_heater),
            "target": state.temp_target and round(state.temp_target),
        }
        if machine != self._machine:
            self._machine = machine
            self._send("machine", **machine)
        if state.brewing:
            self._send_live()
        else:
            self._sent = 0

    @callback
    def _on_room(self) -> None:
        self._send("room", **asdict(self._coordinator.barista.room.now))

    @callback
    def _on_scale(self) -> None:
        scale = self._coordinator.scale
        reading = scale and scale.reading
        self._send(
            "scale",
            connected=scale is not None and scale.connected,
            weight=reading and shown(reading.weight),
            flow=reading and shown(reading.flow),
            timer=reading and shown(reading.timer),
            battery=reading and reading.battery,
            **({"retrying": True} if scale and scale.error and not self._coordinator.paused else {}),
        )

    def _send_live(self) -> None:
        """Neue Messpunkte schicken, nach einem Sprung die ganze Kurve."""
        state = self._coordinator.state
        samples = state.samples
        # Bei sehr langen Bezügen dünnt der Parser die Kurve aus, dann ist die Zählung hinfällig.
        moved = self._sent > len(samples) or (
            self._sent > 0 and samples[self._sent - 1].t != self._last_time
        )
        start = 0 if moved else self._sent
        if (new := samples[start:]) or start == 0:
            used = self._coordinator.barista.started
            self._send(
                "live",
                beans=used and used.beans,
                profile=used and used.profile,
                grinder=used and used.grinder,
                reset=start == 0,
                target=state.weight_target,
                curve={
                    key: [round(getattr(sample, name), 2) for sample in new]
                    for key, name in LIVE_VALUES.items()
                },
            )
            self._sent, self._last_time = len(samples), samples[-1].t


def _describe(barista: Barista, language: str) -> dict[str, Any]:
    """Alles, was die Karte außer den Kurven braucht."""
    return {
        "headline": barista.headline(language),
        "text": barista.text(language),
        "current": barista.current.id,
        "prepared": barista.prepared,
        "undoable": barista.undoable,
        "default_dose": barista.setup_of(None).dose_g,
        "grind": barista.grind,
        "grind_step": barista.setup.grind_step,
        "repeat": (shot := barista.repeating) and shot.id,
        "grinder": barista.grinder.id,
        "grinders": [
            {
                "id": grinder.id,
                "name": barista.grinder_name(grinder, language),
                "named": grinder.name is not None,
                "grind_step": (setup := barista.setup_of(grinder.id)).grind_step,
                "finer_is_smaller": setup.finer_is_smaller,
                "shots": sum(shot.grinder == grinder.id for shot in barista.shots),
            }
            for grinder in barista.grinders
        ],
        "beans": [
            {
                "id": beans.id,
                "name": barista.name(beans, language),
                "named": beans.name is not None,
                "roast": beans.roast,
                "shots": len(barista.shots_with(beans.id)),
                "selected": beans.selected,
                "profiles": [
                    {
                        "id": profile.id,
                        "name": profile.label(language),
                        "named": profile.name is not None,
                        "dose_g": profile.dose_g,
                        "shots": len(barista.shots_with(beans.id, profile=profile.id)),
                    }
                    for profile in beans.profiles
                ],
                # die Vorlage zu jedem Profil und jeder Mühle
                "good": [
                    good.id
                    for profile in beans.profiles
                    for grinder in barista.grinders
                    if (good := barista.good_shot(beans.id, grinder.id, profile.id)) is not None
                ],
            }
            for beans in barista.beans
        ],
        "shots": [_describe_shot(barista, shot) for shot in reversed(barista.shots)],
    }


def _temperature_preview(shot: Shot) -> list[float]:
    """Kleine Verlaufsgrafik, ohne für jede Zeile die ganze Kurve abzurufen."""
    values = shot.curve.get("temp", [])
    if len(values) <= 20:
        return values
    return [values[round(i * (len(values) - 1) / 19)] for i in range(20)]


def _describe_shot(barista: Barista, shot: Shot) -> dict[str, Any]:
    brew = barista.brew(shot)
    m, dose = shot.metrics, brew.setup.dose_g
    if brew.pressure_profile:
        measure, (low, high) = "flow", brew.window.flow
    else:
        measure, low, high = "pressure", brew.window.pressure[1], MAX_PRESSURE_BAR
    return {
        "id": shot.id,
        "at": shot.at.isoformat(),
        "beans": shot.beans,
        "profile": shot.profile,
        "confirmed": shot.confirmed,
        "taste": shot.taste,
        "strength": shot.strength.name.lower(),
        "grind": shot.grind,
        "dose": dose,
        "duration": round(m.duration_s, 1),
        "weight": round(m.weight_g, 1),
        "target": round(m.target_weight_g, 1),
        "ratio": round(m.weight_g / dose, 2),
        "temp": round(m.target_temp_c, 1),
        "brew_temp": round(m.brew_temp_c, 1),
        "temp_preview": _temperature_preview(shot),
        "pressure": round(m.pressure_bar, 1),
        "flow": round(m.flow_ml_s, 1),
        "good_range": {"measure": measure, "from": low, "to": high},
        "complete": m.complete,
        "grinder": shot.grinder,
        "room": asdict(shot.room),
        "saved": shot.saved,
        "name": shot.name,
        "note": shot.note,
    }


# ---------------------------------------------------------------------- Befehle


type _Action = Callable[[Barista, dict[str, Any]], Any]


def _command(
    name: str, schema: dict[Any, Any], policy: str = POLICY_CONTROL, *, persist: bool = False
) -> Callable[[_Action], Callable[..., None]]:
    """Befehl an den Barista einer Maschine."""

    def decorate(action: _Action) -> Callable[..., None]:
        @websocket_api.websocket_command(
            {vol.Required("type"): f"{DOMAIN}/{name}", vol.Required("entry_id"): str, **schema}
        )
        @websocket_api.async_response
        async def handle(
            hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
        ) -> None:
            if (coordinator := _coordinator(hass, msg["entry_id"])) is None:
                connection.send_error(msg["id"], "not_ready", "Roxy is not ready")
                return
            if not _may(hass, connection, coordinator, policy):
                raise Unauthorized
            try:
                result = action(coordinator.barista, msg)
                if persist:
                    await coordinator.barista.async_save()
            except KeyError:
                connection.send_error(
                    msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown shot, beans, profile or grinder"
                )
            except NameTaken as err:
                connection.send_error(msg["id"], "name_taken", str(err))
            else:
                connection.send_result(msg["id"], result)

        return handle

    return decorate


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/release",
        vol.Required("entry_id"): str,
        vol.Required("on"): bool,
    }
)
@callback
def _release(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Verbindung für die Roxy-App freigeben oder zurückholen."""
    if (coordinator := _coordinator(hass, msg["entry_id"])) is None:
        connection.send_error(msg["id"], "not_ready", "Roxy is not ready")
        return
    if not _may(hass, connection, coordinator, POLICY_CONTROL):
        raise Unauthorized
    if msg["on"]:
        coordinator.async_pause()
    else:
        coordinator.async_resume()
    connection.send_result(msg["id"])


def _positive_id(value: object) -> int:
    if type(value) is not int or value < 1:
        raise vol.Invalid("Expected a positive ID")
    return value


_SHOT = {vol.Required("shot"): _positive_id}
_BEANS = {vol.Required("beans"): _positive_id}
_PROFILE = {**_BEANS, vol.Required("profile"): _positive_id}
_GRINDER = {vol.Required("grinder"): _positive_id}
_GRIND = vol.All(vol.Coerce(float), vol.Range(0, MAX_GRIND))
_TEXT = vol.Any(None, str)
_MILL = {
    vol.Optional("name"): _TEXT,
    vol.Optional("grind_step"): vol.All(vol.Coerce(float), vol.Range(0.01, 100)),
    vol.Optional("finer_is_smaller"): bool,
}


@_command("shot", {**_SHOT, vol.Required("language"): str}, POLICY_READ)
def _shot(barista: Barista, msg: dict[str, Any]) -> dict[str, Any]:
    """Kurve und Rat zu einem Bezug."""
    shot = barista.shot(msg["shot"])
    return {
        "headline": barista.headline_on(shot, msg["language"]),
        "text": barista.text_on(shot, msg["language"], ask=False),
        # Früher blieb nur die Solltemperatur der Hauptstufe erhalten.
        "curve": {
            "temp_target": [shot.metrics.target_temp_c] * len(shot.curve["time_s"]),
            **shot.curve,
        },
    }


@_command(
    "rate",
    {
        **_SHOT,
        vol.Required("taste"): vol.Any(None, vol.In([taste.value for taste in Taste])),
        vol.Optional("strength", default="normal"): vol.In(
            [strength.name.lower() for strength in Strength]
        ),
    },
)
def _rate(barista: Barista, msg: dict[str, Any]) -> None:
    taste = msg["taste"] and Taste(msg["taste"])
    barista.async_rate(taste, Strength[msg["strength"].upper()], msg["shot"])


@_command("shot/move", {**_SHOT, **_BEANS})
def _move_shot(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_move_shot(msg["shot"], msg["beans"])


@_command("shot/assign", {**_SHOT, **_PROFILE}, persist=True)
def _assign_shot(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_assign_shot(msg["shot"], msg["beans"], msg["profile"])


@_command("shot/undo", _SHOT, persist=True)
def _undo_assignment(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_undo_assignment(msg["shot"])


@_command("shot/delete", _SHOT)
def _delete_shot(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_delete_shot(msg["shot"])


@_command(
    "shot/update",
    {
        **_SHOT,
        vol.Optional("saved"): bool,
        vol.Optional("name"): _TEXT,
        vol.Optional("note"): _TEXT,
        vol.Optional("beans"): _positive_id,
        vol.Optional("profile"): _positive_id,
        vol.Optional("grinder"): _positive_id,
        vol.Optional("grind"): vol.Any(None, _GRIND),
    },
    persist=True,
)
def _update_shot(barista: Barista, msg: dict[str, Any]) -> None:
    keys = ("saved", "name", "note", "beans", "profile", "grinder", "grind")
    barista.async_update_shot(msg["shot"], **{key: msg[key] for key in keys if key in msg})


@_command("shot/repeat", {vol.Required("shot"): vol.Any(None, _positive_id)})
def _repeat_shot(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_repeat(msg["shot"])


@_command("grinder/add", _MILL)
def _add_grinder(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_new_grinder(**_mill_changes(msg))


@_command("grinder/select", _GRINDER)
def _select_grinder(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_select_grinder(msg["grinder"])


@_command("grinder/update", {**_GRINDER, **_MILL})
def _update_grinder(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_update_grinder(msg["grinder"], **_mill_changes(msg))


@_command("grinder/delete", _GRINDER)
def _delete_grinder(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_delete_grinder(msg["grinder"])


def _mill_changes(msg: dict[str, Any]) -> dict[str, Any]:
    return {key: msg[key] for key in ("name", "grind_step", "finer_is_smaller") if key in msg}


@_command("grind", {vol.Required("value"): _GRIND})
def _grind(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_set_grind(msg["value"])


@_command("beans/add", {vol.Optional("name"): str, vol.Optional("roast"): _ROAST})
def _add_beans(barista: Barista, msg: dict[str, Any]) -> None:
    roast = msg.get("roast")
    barista.async_new_beans(msg.get("name"), roast and Roast(roast))


@_command("beans/select", {**_BEANS, vol.Optional("profile"): _positive_id})
def _select_beans(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_select_beans(msg["beans"], msg.get("profile"))


@_command(
    "profile/set",
    {
        **_BEANS,
        vol.Optional("profile"): _positive_id,
        vol.Required("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=40)),
        vol.Required("dose_g"): vol.Any(None, vol.All(vol.Coerce(float), vol.Range(5, 40))),
    },
)
def _set_profile(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_set_profile(msg["beans"], msg["name"], msg["dose_g"], msg.get("profile"))


@_command("profile/delete", _PROFILE)
def _delete_profile(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_delete_profile(msg["beans"], msg["profile"])


@_command("beans/update", {**_BEANS, vol.Optional("name"): str, vol.Optional("roast"): _ROAST})
def _update_beans(barista: Barista, msg: dict[str, Any]) -> None:
    changes = {key: msg[key] for key in ("name", "roast") if key in msg}
    if changes.get("roast"):
        changes["roast"] = Roast(changes["roast"])
    barista.async_update_beans(msg["beans"], **changes)


@_command("beans/delete", _BEANS)
def _delete_beans(barista: Barista, msg: dict[str, Any]) -> None:
    barista.async_delete_beans(msg["beans"])


_COMMANDS = (
    _subscribe, _release, _shot, _rate, _move_shot, _assign_shot, _undo_assignment, _delete_shot, _grind,
    _set_profile, _delete_profile,
    _add_beans, _select_beans, _update_beans, _delete_beans, _update_shot, _repeat_shot,
    _add_grinder, _select_grinder, _update_grinder, _delete_grinder,
)
