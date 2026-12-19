"""Parser gegen einen aufgezeichneten Bezug (24,9 s / 28,7 g laut roxy-display)."""

from pathlib import Path

from custom_components.roxy.protocol import RoxyParser, Update, decode, parse_floats

REPLAY = Path(__file__).with_name("roxy_replay.txt").read_text().split()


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
    assert 85 < shot.avg_brew_temp_c < 95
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
