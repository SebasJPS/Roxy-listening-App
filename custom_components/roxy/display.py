"""Alles für ein kleines Wanddisplay in einer Entität, vor allem für das Tessera-Plugin (tessera/).

Tessera schickt Kacheln, an denen ein `sensor` hängt, höchstens alle fünf Sekunden. Für einen
Bezug von 30 Sekunden ist das zu selten, ein `binary_sensor` kommt sofort an. Eine Kachel bekommt
außerdem nur rund 2,6 KB und jeden Text auf 48 Byte gekürzt. Deshalb stehen hier Kurven mit
wenigen Punkten in gleichem Abstand, und der Rat kommt in Stücken.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
import time
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import callback

from . import phrases
from .barista import Barista, Shot
from .coordinator import RoxyCoordinator
from .entity import RoxyEntity

CURVE_POINTS = 48
LIVE_SPAN_S = 30.0  # so breit ist die Kurve während des Bezugs mindestens
LIVE_UPDATE_S = 0.9  # jede Änderung ist eine Nachricht an jedes Display
CHUNK_BYTES = 46

DISPLAY = BinarySensorEntityDescription(
    key="display", translation_key="espresso_display", entity_category=EntityCategory.DIAGNOSTIC
)


class RoxyDisplay(RoxyEntity, BinarySensorEntity):
    """An, solange ein Bezug läuft. Was zu sehen sein soll, steht in den Attributen."""

    _unrecorded_attributes = frozenset(
        {
            "phase", "heater", "target", "seconds", "pressure", "weight", "target_weight",
            "temperature", "shot_at", "points", "pressures", "good_pressures", "headline",
            "advice", "beans", "may_rate", "shot_id", "shot_taste",
        }
    )  # fmt: skip

    def __init__(
        self, coordinator: RoxyCoordinator, description: BinarySensorEntityDescription
    ) -> None:
        super().__init__(coordinator, description)
        self._written = 0.0  # time.monotonic()
        self._brewing = False

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.barista.async_add_listener(self.async_write_ha_state)
        )

    @callback
    def _handle_update(self) -> None:
        """Während des Bezugs ausdünnen, Anfang und Ende aber sofort zeigen."""
        brewing, now = self.coordinator.state.brewing, time.monotonic()
        if brewing and self._brewing and now - self._written < LIVE_UPDATE_S:
            return
        self._brewing, self._written = brewing, now
        self.async_write_ha_state()

    @property
    def is_on(self) -> bool:
        return self.coordinator.state.brewing

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        coordinator, language = self.coordinator, self.hass.config.language
        barista, state = coordinator.barista, coordinator.state
        shot = _shown(barista)
        used = barista.started if state.brewing else None
        rateable = shot if not state.brewing and shot is barista.last_shot else None
        return {
            "phase": _phase(coordinator),
            "heater": _whole(state.temp_heater),
            "target": _whole(state.temp_target),
            **(self._live() if state.brewing else _result(barista, shot)),
            "headline": chunks(_spoken_arrow(barista.headline(language), language)),
            "advice": chunks(_spoken_arrow(barista.text(language), language)),
            "beans": barista.combination(
                used.beans if used else barista.current.id,
                used.profile if used else barista.profile.id,
                language,
            ),
            # ID und Geschmack gemeinsam liefern, auch wenn das Auswahlfeld schon weiter ist.
            "may_rate": rateable is not None,
            "shot_id": rateable.id if rateable else None,
            "shot_taste": (rateable.taste or "unrated") if rateable else None,
        }

    def _live(self) -> dict[str, Any]:
        state, barista = self.coordinator.state, self.coordinator.barista
        used = barista.started
        good = barista.good_shot(used.beans, used.grinder, used.profile) if used else None
        return {
            "seconds": round(state.shot_time_s, 1),
            "pressure": round(state.pressure, 1),
            "weight": round(state.weight, 1),
            "target_weight": round(state.weight_target, 1),
            "temperature": _whole(state.temp_brew),
            "shot_at": None,
            **_curves(
                [sample.t for sample in state.samples],
                [sample.pressure for sample in state.samples],
                good,
                LIVE_SPAN_S,
            ),
        }


def _phase(coordinator: RoxyCoordinator) -> str:
    if coordinator.paused:
        return "paused"
    if not coordinator.connected:
        return "off"
    if coordinator.state.brewing:
        return "brewing"
    if coordinator.ready is None:
        return "on"
    return "ready" if coordinator.ready else "heating"


def _shown(barista: Barista) -> Shot | None:
    """Wie auf der Karte: der letzte Bezug mit den Bohnen, die gerade in der Mühle sind."""
    shots = barista.shots_with(barista.current.id, profile=barista.profile.id)
    return shots[-1] if shots else None


def _result(barista: Barista, shot: Shot | None) -> dict[str, Any]:
    if shot is None:
        nothing = dict.fromkeys(
            ("seconds", "pressure", "weight", "target_weight", "temperature", "shot_at")
        )
        return {**nothing, **_curves([], [], None)}
    metrics = shot.metrics
    good = barista.good_shot(shot.beans, shot.grinder, shot.profile)
    return {
        "seconds": round(metrics.duration_s, 1),
        "pressure": round(metrics.pressure_bar, 1),
        "weight": round(metrics.weight_g, 1),
        "target_weight": round(metrics.target_weight_g, 1),
        "temperature": _whole(metrics.target_temp_c),
        "shot_at": shot.at.isoformat(),
        **_curves(
            shot.curve["time_s"], shot.curve["pressure"], good if good is not shot else None
        ),
    }


def _curves(
    times: Sequence[float], pressures: Sequence[float], good: Shot | None, span: float = 0
) -> dict[str, Any]:
    """Druck und dahinter der letzte gute Bezug, auf derselben Zeitachse mit `points` Punkten."""
    good_times = good.curve["time_s"] if good else []
    length = max(span, *times[-1:], *good_times[-1:], 1)
    step = length / (CURVE_POINTS - 1)
    return {
        "points": CURVE_POINTS,
        "pressures": resampled(times, pressures, step),
        "good_pressures": resampled(good_times, good.curve["pressure"], step) if good else [],
    }


def resampled(times: Sequence[float], values: Sequence[float], step: float) -> list[float]:
    """Werte alle `step` Sekunden ab 0 bis zum letzten Messpunkt."""
    if not times:
        return []
    segments = [*pairwise(zip(times, values, strict=True))] or [((times[0], values[0]),) * 2]
    out: list[float] = []
    index = 0
    # Die Division trifft das Ende nicht immer genau.
    for number in range(int(times[-1] / step + 1e-6) + 1):
        at = number * step
        while index < len(segments) - 1 and at > segments[index][1][0]:
            index += 1
        (t0, v0), (t1, v1) = segments[index]
        share = min(max((at - t0) / (t1 - t0), 0), 1) if t1 > t0 else 0
        out.append(round(v0 + (v1 - v0) * share, 1))
    return out


def chunks(text: str | None) -> list[str]:
    """Text an Leerzeichen in Stücke teilen, die Tessera nicht kürzt."""
    out: list[str] = []
    for word in (text or "").split():
        if out and len(f"{out[-1]} {word}".encode()) <= CHUNK_BYTES:
            out[-1] += f" {word}"
            continue
        while len(word.encode()) > CHUNK_BYTES:
            head = word.encode()[:CHUNK_BYTES].decode(errors="ignore")
            out.append(head)
            word = word[len(head) :]
        out.append(word)
    return out


def _spoken_arrow(text: str | None, language: str) -> str | None:
    """Die Schriften der Displays haben keinen Pfeil."""
    return text and text.replace("→", phrases.say("show.to", language))


def _whole(value: float | None) -> int | None:
    return None if value is None else round(value)
