"""Parser gegen einen aufgezeichneten Bezug (24,9 s / 28,7 g laut roxy-display)."""

import pytest

from custom_components.roxy.protocol import (
    MAX_SAMPLES,
    RoxyParser,
    Update,
    decode,
    parse_floats,
)

from .common import REPLAY


def test_replay_shot():
    p = RoxyParser()
    flags = Update.NONE
    for line in REPLAY:
        flags |= p.feed(line)
    assert flags & Update.SHOT_STARTED and flags & Update.SHOT_ENDED
    shot = p.last_shot
    assert shot is not None
    assert round(shot.duration_s, 1) == 24.9
    assert round(shot.weight_g, 1) == 28.7
    assert shot.target_weight_g == 30.5
    assert 6 < shot.max_pressure_bar <= 10
    # Ohne das Aufwärmen am Anfang: Der Schnitt über alles wären irreführende 90,1 °C.
    assert shot.avg_brew_temp_c == pytest.approx(91.5, abs=0.05)
    assert not p.state.brewing
    assert len(shot.curve()["pressure"]) == len(shot.samples) > 40


def test_temp_and_invalid():
    p = RoxyParser()
    assert p.feed("TEMP:92.00;91.34;37.23;78.81;0") == Update.DATA
    assert p.state.temp_heater == 91.34 and p.state.temp_brew == 78.81
    # abgeschnittene Nachricht (MTU 23 → 20 Byte Nutzlast)
    assert p.feed("SHOT:10.00;6.31;1.6") == Update.INVALID
    assert p.feed("HELLO") == Update.INVALID
    assert decode(bytearray(b"TEMP:1;2;3;4\x00\r\n")) == "TEMP:1;2;3;4"
    assert parse_floats("1;2;x;4") == [1.0, 2.0]


def test_trailing_updates_weight():
    p = RoxyParser()
    p.feed("SHOT:10;6;1.6;1.6;92;91;90;92;30.5;10.0;10000;8;1;0;1")
    f = p.feed("SHOT:0;0;0;0;92;91;90;92;30.5;20.0;20000;16;0;3;0")
    assert f & Update.SHOT_ENDED
    f = p.feed("SHOT:0;0;0;0;92;91;90;92;30.5;20.6;20400;16;0;3;0")
    assert f & Update.TRAILING
    assert p.last_shot.weight_g == 20.6 and p.last_shot.duration_s == 20.0


def test_moved_cup_does_not_change_final_weight():
    """Nach dem Bezug zählt nur Nachtropfen, nicht das Wegnehmen oder Andrücken der Tasse."""
    p = RoxyParser()
    p.feed("SHOT:10;6;1.6;1.6;92;91;90;92;30.5;28.0;24000;8;1;0;1")
    p.feed("SHOT:0;0;0;0;92;91;90;92;30.5;28.7;24800;16;0;3;0")
    for weight in (29.1, 95.0, 12.0, -45.0):
        p.feed(f"SHOT:0;0;0;0;92;91;90;92;30.5;{weight};25200;16;0;3;0")
    assert p.last_shot.weight_g == 29.1
    assert p.state.weight == -45.0  # die Live-Anzeige folgt weiter der Waage


@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
def test_not_a_number_keeps_the_last_value(value):
    """Home Assistant weist solche Werte mit einer Ausnahme zurück. Der Rest zählt trotzdem."""
    p = RoxyParser()
    p.feed("TEMP:92;91;37;80;0")
    assert p.feed(f"TEMP:92;91.5;37;{value};0") == Update.DATA
    assert (p.state.temp_heater, p.state.temp_brew) == (91.5, 80)


def test_shot_ends_despite_not_a_number():
    p = RoxyParser()
    p.feed("SHOT:10;6;1.6;1.6;92;91;90;92;30.5;28.0;24000;8;1;0;1")
    assert p.feed("SHOT:0;0;0;0;92;91;nan;92;30.5;nan;24800;16;0;3;0") & Update.SHOT_ENDED
    assert p.last_shot.weight_g == 28.0


def test_long_shot_keeps_the_whole_curve():
    p = RoxyParser()
    packets = 1100  # 440 s
    for i in range(packets):
        temp = 80 if i < packets / 2 else 90
        p.feed(f"SHOT:10;3;1;1;92;91;90;{temp};300;{i};{i * 400};0;1;0;1")
    p.feed(f"SHOT:0;0;0;0;92;91;90;90;300;{packets};{packets * 400};0;0;3;0")
    times = p.last_shot.curve()["time_s"]
    assert len(times) <= MAX_SAMPLES
    assert times[0] == 0 and times[-1] == pytest.approx(packets * 0.4, abs=4)
    assert max(b - a for a, b in zip(times, times[1:])) == pytest.approx(1.6)  # gleichmäßig
    assert p.last_shot.avg_brew_temp_c == pytest.approx(85, abs=0.1)


@pytest.mark.parametrize(("first_ms", "complete"), [(0, True), (400, True), (15000, False)])
def test_shot_seen_from_the_middle_is_incomplete(first_ms, complete):
    p = RoxyParser()
    p.feed(f"SHOT:10;6;1.6;1.6;92;91;90;92;30.5;12;{first_ms};8;1;0;1")
    p.feed("SHOT:0;0;0;0;92;91;90;92;30.5;30;25000;16;0;3;0")
    assert p.last_shot.complete is complete


def _feed_run(p, clock, start_s, end_s, weight=0.0):
    """Pumpe läuft von `start_s` bis `end_s`, danach ein Paket mit Pumpe aus. Gibt alle Flags zurück."""
    flags = Update.NONE
    for t in range(start_s, end_s):
        flags |= p.feed(f"SHOT:10;6;1.6;1.6;92;91;90;92;36;{weight};{t * 1000};0;1;0;1")
        clock[0] += 1
    return flags | p.feed(f"SHOT:0;0;0;0;92;91;90;92;36;{weight};{end_s * 1000};0;0;0;0")


def test_pump_pause_belongs_to_the_shot():
    """Beim Blooming ruht die Pumpe nach dem Füllen, die Bezugszeit läuft weiter."""
    clock = [100.0]
    p = RoxyParser(clock=lambda: clock[0])
    _feed_run(p, clock, 0, 8)
    clock[0] += 10
    flags = _feed_run(p, clock, 18, 43, weight=36)
    assert flags & Update.SHOT_RESUMED and not flags & Update.SHOT_STARTED
    shot = p.last_shot
    assert (shot.duration_s, shot.weight_g, shot.complete) == (43, 36, True)
    assert [s.t for s in shot.samples] == [*range(8), *range(18, 43)]


def test_shot_right_after_a_short_flush_is_a_new_one():
    clock = [100.0]
    p = RoxyParser(clock=lambda: clock[0])
    _feed_run(p, clock, 0, 2)
    flags = _feed_run(p, clock, 0, 25, weight=36)
    assert flags & Update.SHOT_STARTED and not flags & Update.SHOT_RESUMED
    assert p.last_shot.samples[0].t == 0 and len(p.last_shot.samples) == 25
