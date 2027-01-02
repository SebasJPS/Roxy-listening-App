"""Parser für die Bluetooth-Textnachrichten der Roxy Espresso (nur lesend).

Reines Python ohne Home-Assistant-Abhängigkeit, damit es sich ohne HA testen lässt.
Protokoll und Feldbelegung nach https://github.com/jeurgen/roxy-display (docs/PROTOCOL.md, MIT).

SHOT:<15 Felder, ';'-getrennt>  – alle ~400 ms während des Bezugs
  [0]  Druck-Ziel oder -Grenze     [1]  Druck gemessen (bar)
  [2]  Fluss-Ziel oder -Grenze     [3]  Fluss gemessen (ml/s)
  [4]  Zieltemperatur (°C)         [5]  Heizer-Temperatur (°C)
  [6]  zweiter Fühler? (°C)        [7]  Brühtemperatur (°C)
  [8]  Zielgewicht (g)             [9]  Gewicht (g)
  [10] Bezugszeit (ms)             [11] = 0,8 × Gewicht (unklar)
  [12] Pumpe an (1/0)              [13] Ende-Code (3 = fertig?)
  [14] Stufe des Profils, ab 0 gezählt (0 = Füllen; aufgezeichnet ist nur ein Profil mit 2 Stufen)
TEMP:<Ziel>;<Heizer>;<zweiter Fühler?>;<Brühtemp>;<?>  – alle 1–2 s

Jede Profilstufe regelt entweder den Fluss (dann ist [0] die Druckgrenze, üblich 10 bar) oder
den Druck (dann ist [2] die Flussgrenze von 5 ml/s).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import IntFlag
from math import isfinite
import time

SHOT_FIELDS = 15
TEMP_FIELDS = 4
MAX_SAMPLES = 400  # 400 × 0,4 s = 160 s; längere Bezüge werden ausgedünnt
RESUME_TOLERANCE_S = 3.0  # Spielraum für verzögert zugestellte Pakete
DRIP_G = 0.5  # ab diesem Gewicht läuft es in die Tasse
MAX_DRIP_G = 5.0  # mehr tropft zwischen zwei Paketen nicht nach: dann wurde die Tasse bewegt
# Spülen und Heißwasser laufen fast drucklos (Aufzeichnung: 4,4 ml/s bei unter 0,2 bar), beim
# Rückspülen kommt nichts in die Tasse.
COFFEE_MIN_BAR = 1.0
COFFEE_MIN_G = 5.0
CHOKED_MIN_S = 20.0  # so lange Druck und kaum etwas in der Tasse: viel zu fein gemahlen


class Update(IntFlag):
    """Was eine Nachricht bewirkt hat."""

    NONE = 0
    DATA = 1  # Werte haben sich geändert
    SHOT_STARTED = 2
    SHOT_ENDED = 4
    TRAILING = 8  # Nachlauf-Paket nach dem Bezug (Endgewicht)
    INVALID = 16  # unvollständige oder unbekannte Nachricht
    SHOT_RESUMED = 32  # Bezug läuft nach Verbindungsabbruch oder Pumpenpause weiter


@dataclass
class ShotSample:
    """Ein Messpunkt der Bezugskurve."""

    t: float  # s
    pressure: float  # bar
    flow: float  # ml/s
    weight: float  # g
    temp: float  # °C Brühtemperatur
    temp_target: float  # °C
    pressure_target: float  # bar, Ziel oder Grenze
    flow_target: float  # ml/s, Ziel oder Grenze
    step: int  # Profilstufe, 0 = Füllen


def pouring(samples: list[ShotSample]) -> list[ShotSample]:
    """Messpunkte ab dem ersten Tropfen; lief nichts in die Tasse, alle."""
    first = next((i for i, s in enumerate(samples) if s.weight >= DRIP_G), 0)
    return samples[first:]


@dataclass
class ShotResult:
    """Zusammenfassung eines abgeschlossenen Bezugs."""

    duration_s: float
    weight_g: float
    target_weight_g: float
    max_pressure_bar: float
    avg_brew_temp_c: float | None  # ab dem ersten Tropfen, vorher wärmt sich der Fühler auf
    samples: list[ShotSample] = field(default_factory=list)
    complete: bool = True  # False: Anfang oder Ende fehlt, weil die Verbindung nicht stand

    @property
    def is_coffee(self) -> bool:
        """Kaffee und nicht Spülen, Rückspülen oder Heißwasser?"""
        return self.max_pressure_bar >= COFFEE_MIN_BAR and (
            self.weight_g >= COFFEE_MIN_G
            or self.duration_s >= CHOKED_MIN_S
            or not self.complete
        )

    def summary(self) -> dict[str, float | bool | None]:
        """Kurzform für Ereignisdaten."""
        return {
            "duration_s": round(self.duration_s, 1),
            "weight_g": round(self.weight_g, 1),
            "target_weight_g": round(self.target_weight_g, 1),
            "max_pressure_bar": round(self.max_pressure_bar, 1),
            "avg_brew_temp_c": (
                None if self.avg_brew_temp_c is None else round(self.avg_brew_temp_c, 1)
            ),
            "complete": self.complete,
        }

    def curve(self) -> dict[str, list[float]]:
        """Kurve als Spalten (für Diagramm-Karten)."""
        return {
            "time_s": [round(s.t, 1) for s in self.samples],
            "pressure": [round(s.pressure, 2) for s in self.samples],
            "flow": [round(s.flow, 2) for s in self.samples],
            "weight": [round(s.weight, 1) for s in self.samples],
            "temp": [round(s.temp, 1) for s in self.samples],
            "temp_target": [round(s.temp_target, 1) for s in self.samples],
        }


@dataclass
class RoxyState:
    """Aktueller Zustand der Maschine, so wie er aus den Nachrichten hervorgeht."""

    have_temp: bool = False
    temp_target: float | None = None
    temp_heater: float | None = None
    temp_brew: float | None = None

    brewing: bool = False
    pressure: float | None = None
    flow: float | None = None
    weight: float | None = None
    weight_target: float | None = None
    shot_time_s: float | None = None
    max_pressure: float = 0.0
    samples: list[ShotSample] = field(default_factory=list)
    packets: int = 0  # Pakete des laufenden Bezugs
    every: int = 1  # nur jedes wievielte Paket wird Messpunkt


def parse_floats(payload: str) -> list[float]:
    """'1.0;2.5;x' -> [1.0, 2.5] (bricht beim ersten ungültigen Feld ab)."""
    out: list[float] = []
    for part in payload.split(";"):
        try:
            out.append(float(part))
        except ValueError:
            break
    return out


def _finite(fields: list[float], last: list[float]) -> list[float]:
    """"nan" und "inf" nimmt Home Assistant nicht an: Dafür gilt der letzte brauchbare Wert."""
    return [new if isfinite(new) else old for new, old in zip(fields, last)]


def decode(data: bytes | bytearray) -> str:
    """Rohdaten einer Benachrichtigung in Text umwandeln."""
    return bytes(data).decode("ascii", "replace").strip("\x00\r\n ")


class RoxyParser:
    """Wertet SHOT:- und TEMP:-Nachrichten aus und erkennt Beginn und Ende eines Bezugs."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.state = RoxyState()
        self.last_shot: ShotResult | None = None
        # Stand beim letzten Abbruch oder Pumpenstopp: Läuft die Bezugszeit danach weiter, war es
        # nur eine Unterbrechung.
        self.interrupted: RoxyState | None = None
        self._shot_time_at = 0.0  # Empfangszeit der letzten Bezugszeit
        self._temp_fields: list[float] = [0.0] * TEMP_FIELDS
        self._shot_fields: list[float] = [0.0] * SHOT_FIELDS

    def reset_live(self) -> ShotResult | None:
        """Nach Verbindungsabbruch: laufende Werte verwerfen, letzten Bezug behalten.

        Lief gerade ein Bezug, kommt sein bisheriges Ergebnis zurück. Solange
        `interrupted` gesetzt ist, kann er nach dem Neuverbinden weiterlaufen.
        """
        st = self.state
        self.state = RoxyState(weight_target=st.weight_target)
        if not st.brewing:
            return None
        self.interrupted = st
        return self._result(st, complete=False)

    def feed(self, msg: str) -> Update:
        """Eine Nachricht verarbeiten."""
        if msg.startswith("SHOT:"):
            return self._shot(parse_floats(msg[5:]))
        if msg.startswith("TEMP:"):
            return self._temp(parse_floats(msg[5:]))
        return Update.INVALID

    def _temp(self, f: list[float]) -> Update:
        if len(f) < TEMP_FIELDS:
            return Update.INVALID
        f = self._temp_fields = _finite(f, self._temp_fields)
        st = self.state
        st.temp_target, st.temp_heater, st.temp_brew = f[0], f[1], f[3]
        st.have_temp = True
        return Update.DATA

    def _shot(self, f: list[float]) -> Update:
        if len(f) < SHOT_FIELDS:
            return Update.INVALID
        f = self._shot_fields = _finite(f, self._shot_fields)
        st = self.state
        pump = f[12] > 0.5
        result = Update.DATA

        if not pump and not st.brewing:
            # Nachlauf-Pakete: Zeit bleibt stehen, nur das Gewicht läuft noch nach.
            if self.last_shot is not None and f[9] != st.weight:
                st.weight = f[9]
                if 0 < f[9] - self.last_shot.weight_g <= MAX_DRIP_G:
                    self.last_shot.weight_g = f[9]
                return Update.DATA | Update.TRAILING
            return Update.NONE

        if pump and not st.brewing:
            st.brewing = True
            before, self.interrupted = self.interrupted, None
            if before is not None and self._continues(before, f[10] / 1000.0):
                st.samples, st.packets, st.every = before.samples, before.packets, before.every
                st.max_pressure = before.max_pressure
                result |= Update.SHOT_RESUMED
            else:  # neuer Bezug beginnt
                st.samples, st.packets, st.every = [], 0, 1
                st.max_pressure = 0.0
                result |= Update.SHOT_STARTED

        st.temp_target, st.temp_heater, st.temp_brew = f[4], f[5], f[7]
        st.have_temp = True
        st.weight_target, st.weight, st.shot_time_s = f[8], f[9], f[10] / 1000.0
        self._shot_time_at = self.clock()

        if pump:
            st.pressure, st.flow = f[1], f[3]
            st.max_pressure = max(st.max_pressure, f[1])
            self._sample(
                ShotSample(
                    t=st.shot_time_s,
                    pressure=f[1],
                    flow=f[3],
                    weight=f[9],
                    temp=f[7],
                    temp_target=f[4],
                    pressure_target=f[0],
                    flow_target=f[2],
                    step=int(f[14]),
                )
            )
            return result

        # erstes Paket mit Pumpe aus = Bezug fertig (entspricht der Live-Zeit der App)
        st.brewing = False
        st.pressure = st.flow = 0.0
        self.interrupted = st
        self.last_shot = self._result(st, complete=True)
        return result | Update.SHOT_ENDED

    def _sample(self, sample: ShotSample) -> None:
        """Messpunkt merken. Wird es zu viel, fällt jeder zweite weg statt des Bezugsendes."""
        st = self.state
        if len(st.samples) >= MAX_SAMPLES:
            del st.samples[1::2]
            st.every *= 2
        if st.packets % st.every == 0:
            st.samples.append(sample)
        st.packets += 1

    def _continues(self, before: RoxyState, shot_time_s: float) -> bool:
        """Derselbe Bezug? Dann ist seine Zeit genau so weit gelaufen wie die Uhr."""
        expected = before.shot_time_s + self.clock() - self._shot_time_at
        return (
            shot_time_s >= before.shot_time_s
            and abs(shot_time_s - expected) <= RESUME_TOLERANCE_S
        )

    @staticmethod
    def _result(st: RoxyState, *, complete: bool) -> ShotResult:
        temps = [s.temp for s in pouring(st.samples)]
        return ShotResult(
            duration_s=st.shot_time_s,
            weight_g=st.weight,
            target_weight_g=st.weight_target,
            max_pressure_bar=st.max_pressure,
            avg_brew_temp_c=sum(temps) / len(temps) if temps else None,
            samples=list(st.samples),
            complete=complete and st.samples[0].t <= RESUME_TOLERANCE_S,
        )
