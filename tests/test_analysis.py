"""Kennzahlen eines Bezugs, aus denen der Barista seine Vorschläge ableitet."""

from __future__ import annotations

import json

import pytest

from custom_components.roxy.analysis import Control, ShotMetrics, analyse
from custom_components.roxy.protocol import ShotResult

from .common import REPLAY, play, pump_run

def shot(
    *points: tuple[float, float, float, float],
    pressure_target: float = 10,
    flow_target: float = 1.6,
    steps: tuple[int, ...] = (),
) -> ShotResult:
    """Bezug aus (Zeit s, Druck, Fluss, Gewicht); der letzte Punkt hat die Pumpe aus."""
    lines = [
        f"SHOT:{pressure_target};{p};{flow_target};{f};92;91;90;91.5;36;{w};{int(t * 1000)};0;1;0;{step}"
        for (t, p, f, w), step in zip(points, steps or (1,) * len(points), strict=True)
    ]
    t, _, _, w = points[-1]
    lines.append(f"SHOT:0;0;0;0;92;91;90;91.5;36;{w};{int(t * 1000) + 400};0;0;3;0")
    return play(lines)


def test_recorded_shot():
    m = analyse(play(REPLAY))
    assert m.duration_s == pytest.approx(24.9, abs=0.05)
    assert m.weight_g == pytest.approx(28.7, abs=0.05)
    assert m.target_weight_g == 30.5
    assert m.target_temp_c == 92.0
    assert m.brew_temp_c == pytest.approx(91.5, abs=0.05)
    assert (m.pressure_bar, m.pressure_target_bar) == pytest.approx((6.41, 10))
    assert (m.flow_ml_s, m.flow_target_ml_s) == pytest.approx((1.61, 1.6))
    assert m.pressure_drop_bar == pytest.approx(0.32)  # ruhiger Verlauf, kein Kanal
    assert m.control is Control.FLOW  # 1,6 ml/s gehalten, Druckgrenze 10 bar nie erreicht


def test_pressure_profile():
    """Klassisch 9 bar: Der Druck ist vorgegeben, der Fluss ergibt sich aus dem Mahlgrad."""
    m = analyse(
        shot((1, 4, 4, 0), (6, 9.0, 2.1, 1), (15, 8.9, 1.9, 15), (25, 9.0, 2.2, 36),
             pressure_target=9, flow_target=5)
    )
    assert m.control is Control.PRESSURE
    assert m.flow_ml_s == 2.1


def test_flow_profile_at_the_pressure_limit():
    """Zu fein gemahlen: Die Maschine drosselt den Fluss, statt über 10 bar zu gehen."""
    m = analyse(shot((1, 5, 4, 0), (8, 10.4, 0.9, 1), (20, 10.6, 0.7, 14), (34, 10.1, 1.0, 36)))
    assert m.control is Control.LIMIT


@pytest.mark.parametrize(
    ("pressure", "flow", "control"),
    [(9.9, 2, Control.PRESSURE), (6, 4.9, Control.FLOW)],
)
def test_both_targets_at_their_limit(pressure, flow, control):
    """10 bar und 5 ml/s sind Ziel oder Grenze: Es regelt, was erreicht wird."""
    points = [(t, pressure, flow, t * 1.5) for t in range(25)]
    assert analyse(shot(*points, flow_target=5)).control is control


def test_only_the_main_step_counts():
    """Füllen und kurze Zwischenstufen verfälschen Druck und Fluss sonst."""
    m = analyse(
        shot(
            (0, 0, 4.5, 0), (4, 3, 4.5, 2),  # füllen, erste Tropfen schon dabei
            (8, 7, 1.6, 8), (12, 7, 1.6, 14), (16, 7, 1.6, 20), (20, 7, 1.6, 27),
            (24, 3, 1.0, 36),  # ausklingen
            steps=(0, 0, 1, 1, 1, 1, 2),
        )
    )
    assert m.pressure_bar == 7
    assert m.flow_ml_s == pytest.approx(1.6)


def test_temperature_of_the_main_step():
    """Im Pro-Modus hat jede Stufe eine eigene Temperatur: Der Abfall am Ende ist gewollt."""
    lines = [
        f"SHOT:10;7;1.6;1.6;{target};91;90;{target - 0.5};36;{t * 2};{t * 1000};0;1;0;{step}"
        for t, (target, step) in enumerate([(96, 0)] * 3 + [(94, 1)] * 9 + [(86, 2)] * 6)
    ]
    m = analyse(play([*lines, "SHOT:0;0;0;0;86;91;90;85;36;36;18000;0;0;3;0"]))
    assert (m.target_temp_c, m.brew_temp_c) == (94, 93.5)


def test_sudden_pressure_drop():
    """Bricht der Druck ein, sucht sich das Wasser einen Kanal."""
    steady = [(t, 8 - t * 0.1, 1.6, t * 2) for t in range(10)]
    channel = [(t, 5.2, 1.6, t * 2) for t in range(10, 20)]
    assert analyse(shot(*steady, *channel)).pressure_drop_bar == pytest.approx(1.9, abs=0.2)


def test_falling_target_is_no_channel():
    """Handhebel-Profil: Der Druck soll von 8 auf 3 bar fallen."""
    lines = [
        f"SHOT:{target};{target + 0.1};5;1.8;92;91;90;91.5;36;{t * 2};{t * 1000};0;1;0;1"
        for t, target in enumerate((8, 8, 8, 8, 6, 4, 3, 3, 3))
    ]
    m = analyse(play([*lines, "SHOT:0;0;0;0;92;91;90;91.5;36;18;9000;0;0;3;0"]))
    assert m.control is Control.PRESSURE
    assert m.pressure_drop_bar == pytest.approx(0, abs=0.01)


def test_shot_without_a_drip():
    """Verstopft: Druck am Anschlag, nichts in der Tasse."""
    m = analyse(shot((1, 5, 2, 0), (10, 10, 0.1, 0), (20, 10, 0.0, 0.1)))
    assert m.control is Control.LIMIT


def test_metrics_survive_storage():
    m = analyse(play(REPLAY))
    assert ShotMetrics.from_dict(json.loads(json.dumps(m.as_dict()))) == m


def test_without_target_weight_the_cup_counts():
    assert analyse(play(pump_run(7, 36, target=0))).target_weight_g == 36
