"""Kennzahlen eines Bezugs, aus denen der Barista seine Vorschläge ableitet.

Reines Python ohne Home-Assistant-Abhängigkeit.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum
from statistics import fmean, median, mode
from typing import Any

from .protocol import ShotResult, ShotSample, pouring

# Stehen Ziel und Grenze gemeinsam in einer Nachricht, ist die Grenze an diesen Werten erkennbar.
PRESSURE_LIMIT_BAR = 10.0
FLOW_LIMIT_ML_S = 5.0
FLOW_REACHED = 0.85  # so viel vom Flussziel gilt als erreicht
AT_PRESSURE_LIMIT = 0.9
DROP_WINDOW_S = 1.5  # ein Kanal lässt den Druck in dieser Zeit einbrechen


class Control(StrEnum):
    """Was den Bezug geregelt hat, und damit, woran man den Mahlgrad erkennt."""

    FLOW = "flow"  # Fluss vorgegeben: am Druck
    LIMIT = "limit"  # Fluss vorgegeben, aber an der Druckgrenze gedrosselt: zu fein
    PRESSURE = "pressure"  # Druck vorgegeben: an Fluss und Zeit


@dataclass(frozen=True)
class ShotMetrics:
    """Was der Barista über einen Bezug weiß.

    Druck, Fluss und Temperatur gelten für die Hauptstufe des Profils.
    """

    duration_s: float
    weight_g: float
    target_weight_g: float
    target_temp_c: float
    brew_temp_c: float
    pressure_bar: float
    pressure_target_bar: float
    flow_ml_s: float
    flow_target_ml_s: float
    pressure_drop_bar: float  # stärkster ungewollter Einbruch innerhalb von 1,5 s
    control: Control
    complete: bool

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ShotMetrics:
        return cls(**{**data, "control": Control(data["control"])})


def analyse(shot: ShotResult) -> ShotMetrics:
    """Kennzahlen aus der Bezugskurve berechnen."""
    pour = pouring(shot.samples)
    main_step = mode(s.step for s in pour)
    main = [s for s in pour if s.step == main_step]
    return ShotMetrics(
        duration_s=shot.duration_s,
        weight_g=shot.weight_g,
        target_weight_g=shot.target_weight_g or shot.weight_g,
        target_temp_c=median(s.temp_target for s in main),
        brew_temp_c=fmean(s.temp for s in main),
        pressure_bar=median(s.pressure for s in main),
        pressure_target_bar=median(s.pressure_target for s in main),
        flow_ml_s=median(s.flow for s in main),
        flow_target_ml_s=median(s.flow_target for s in main),
        pressure_drop_bar=_drop(main),
        control=_control(main),
        complete=shot.complete,
    )


def _control(main: list[ShotSample]) -> Control:
    pressure_target = median(s.pressure_target for s in main)
    flow_target = median(s.flow_target for s in main)
    flow_reached = median(s.flow for s in main) >= FLOW_REACHED * flow_target
    pressure_is_limit = pressure_target >= PRESSURE_LIMIT_BAR
    flow_is_limit = flow_target >= FLOW_LIMIT_ML_S
    if pressure_is_limit == flow_is_limit:  # nicht eindeutig: Es regelt, was erreicht wird.
        return Control.FLOW if flow_reached else Control.PRESSURE
    if flow_is_limit:
        return Control.PRESSURE
    throttled = median(s.pressure for s in main) >= AT_PRESSURE_LIMIT * pressure_target
    return Control.LIMIT if throttled and not flow_reached else Control.FLOW


def _drop(main: list[ShotSample]) -> float:
    """Stärkster Druckabfall in kurzer Zeit. Fällt das Ziel mit, war er gewollt."""
    return max(
        (
            (a.pressure - a.pressure_target) - (b.pressure - b.pressure_target)
            for i, a in enumerate(main)
            for b in main[i:]
            if b.t - a.t <= DROP_WINDOW_S
        ),
        default=0.0,
    )
