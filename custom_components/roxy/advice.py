"""Regelwerk des Barista: vom Geschmack und den Bezugsdaten zum Vorschlag.

Reines Python ohne Home-Assistant-Abhängigkeit. Die erste passende Regel gewinnt. Sie nennt Hebel
in der Reihenfolge, in der sie am ehesten helfen. Übersprungen wird, was aus dem Bereich führt, in
dem Espresso gelingt, oder bei diesen Bohnen schon nichts gebracht hat.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from enum import IntEnum, StrEnum
from itertools import pairwise

from .analysis import Control, ShotMetrics


class Taste(StrEnum):
    """Rückmeldung zum letzten Bezug."""

    GOOD = "good"
    SOUR = "sour"
    BITTER = "bitter"
    BURNT = "burnt"
    SOUR_AND_BITTER = "sour_and_bitter"
    SOUR_AND_WATERY = "sour_and_watery"
    WATERY = "watery"
    STRONG = "strong"
    DRY = "dry"
    SALTY = "salty"
    FLAT = "flat"


class Strength(IntEnum):
    """Wie deutlich etwas stört, und damit, wie groß der nächste Schritt wird."""

    MILD = -1
    NORMAL = 0
    STRONG = 1


class Roast(StrEnum):
    LIGHT = "light"
    MEDIUM = "medium"
    DARK = "dark"


class Grind(StrEnum):
    """Was die Messwerte über den Mahlgrad sagen."""

    TOO_COARSE = "too_coarse"
    SOFT = "soft"  # geht noch, am groben Rand
    FITS = "fits"
    TOO_FINE = "too_fine"


class Lever(StrEnum):
    """Was sich ändern lässt."""

    FINER = "finer"
    COARSER = "coarser"
    MORE_YIELD = "more_yield"
    LESS_YIELD = "less_yield"
    HOTTER = "hotter"
    COOLER = "cooler"
    MORE_COFFEE = "more_coffee"
    LESS_COFFEE = "less_coffee"
    DILUTE = "dilute"
    FULL_SHOT = "full_shot"
    FLUSH = "flush"
    PUCK = "puck"
    CLEAN = "clean"
    BEANS = "beans"
    WEIGH = "weigh"
    WATER = "water"

    @property
    def opposite(self) -> Lever | None:
        return _OPPOSITES.get(self)

    @property
    def group(self) -> frozenset[Lever | None]:
        """Hebel und Gegenhebel: Nur einer davon gehört in einen Vorschlag."""
        return frozenset((self, self.opposite))


_PAIRS = (
    (Lever.FINER, Lever.COARSER),
    (Lever.MORE_YIELD, Lever.LESS_YIELD),
    (Lever.HOTTER, Lever.COOLER),
    (Lever.MORE_COFFEE, Lever.LESS_COFFEE),
)
_OPPOSITES = {a: b for pair in _PAIRS for a, b in (pair, pair[::-1])}

# Ob das schon erledigt ist, verraten die Messwerte nicht. Es wird deshalb nur einmal geraten.
_ONLY_ONCE = {
    Lever.MORE_COFFEE, Lever.LESS_COFFEE, Lever.PUCK, Lever.CLEAN,
    Lever.BEANS, Lever.WEIGH, Lever.WATER,
}


class Reason(StrEnum):
    """Befund, auf den sich ein Vorschlag stützt."""

    GOOD = "good"
    NO_SHOT = "no_shot"
    INCOMPLETE = "incomplete"
    NOT_ESPRESSO = "not_espresso"
    STUCK = "stuck"  # mehrere Vorschläge ohne Erfolg
    AS_GOOD = "as_good"  # Druck wie beim letzten guten Bezug
    LAST_GOOD_SETTINGS = "last_good_settings"
    LAST_GOOD_DRIFT = "last_good_drift"
    COLD = "cold"
    HOT = "hot"
    STOPPED_EARLY = "stopped_early"
    CHANNEL = "channel"
    GRIND = "grind"  # was die Messwerte über den Mahlgrad sagen
    RATIO = "ratio"
    LONG = "long"
    THIN = "thin"
    DENSE = "dense"
    DARK = "dark"
    BURNT = "burnt"
    ALREADY_COOL = "already_cool"
    NOT_OVEREXTRACTED = "not_overextracted"
    UNEVEN = "uneven"
    DATA_FITS = "data_fits"


@dataclass(frozen=True)
class Window:
    """Bereich, in dem ein Espresso bei dieser Röstung gelingt."""

    pressure: tuple[float, float]  # bar beim Flussprofil: darunter zu grob, darunter knapp
    flow: tuple[float, float]  # ml/s beim Druckprofil: darunter zu fein, darüber zu grob
    temp: tuple[float, float]  # °C
    ratio: tuple[float, float]  # Brühverhältnis: höchstens so kurz und so lang
    long: float  # ab diesem Verhältnis ist der Espresso lang
    thin: float  # ab diesem Verhältnis ist dünner Geschmack zu erwarten


# Der Druck gilt für 1,6 bis 2,3 ml/s. Der Fluss entspricht 22 bis 35 s für einen Espresso 1:2.
_UNKNOWN = Window((5.0, 6.0), (1.2, 2.5), (88, 95), (1.5, 2.9), long=2.5, thin=2.0)
WINDOWS: dict[Roast | None, Window] = {
    None: _UNKNOWN,
    Roast.LIGHT: Window((4.0, 5.0), (1.2, 3.0), (92, 96), (1.5, 3.3), long=2.8, thin=2.3),
    Roast.MEDIUM: replace(_UNKNOWN, temp=(90, 95)),
    Roast.DARK: Window((5.0, 6.0), (1.2, 2.5), (88, 93), (1.5, 2.5), long=2.2, thin=1.9),
}
MAX_PRESSURE_BAR = 9.0
HIGH_PRESSURE_BAR = 8.0  # passt noch, liegt aber am feinen Rand
GRIND_STEP_BAR = 0.7  # so viel ändert ein Schritt an der Mühle mindestens
# So weit daneben reicht ein Schritt nicht.
FAR_OFF_BAR = 1.5
FAR_OFF_FLOW = 0.6
WRONG_TEMP_C = 2.0
CHANNEL_BAR = 1.0
STOPPED_EARLY = 0.85  # Anteil des Zielgewichts; etwa 2 g weniger sind normal
MIN_RATIO = 1.0  # weniger ist auch als Ristretto keiner mehr
EMPTY_RATIO = 0.5  # darunter wurde von Hand beendet, auch ohne Zielgewicht
DENSE_RATIO = 1.8
ESPRESSO_MAX_RATIO = 4.0
# So weit dürfen die Zielwerte auseinanderliegen und trotzdem vom selben Profil stammen.
SAME_PROFILE_BAR = 0.5
SAME_PROFILE_ML_S = 0.15
SAME_DOSE_G = 0.5  # mehr Unterschied im Sieb verändert Druck und Fluss
# Ab hier bremst das Pulver anders als beim letzten guten Bezug.
DRIFT_BAR = 0.8
DRIFT_FLOW = 1.25
MAX_MISSES = 4  # nach so vielen Vorschlägen ohne Erfolg liegt es selten noch am Rezept
TEMP_STEP_C = 2
# Ab diesem Unterschied kann das Raumklima etwas ausmachen. Genaue Werte kennt niemand, deshalb
# erklärt es höchstens einen anderen Durchlauf und verändert keinen Vorschlag.
HUMIDITY_SHIFT = 12  # Prozentpunkte
ROOM_SHIFT_C = 4.0
COLD_ROOM_C = 17.0
MIN_TEMP_C = 1.0  # so weit schwankt die Maschine von Bezug zu Bezug
MIN_YIELD_G = 1.5
YIELD_STEP = {Strength.MILD: 0.06, Strength.NORMAL: 0.12, Strength.STRONG: 0.2}
MIN_RATIO_STEP = {Strength.MILD: 0.1, Strength.NORMAL: 0.2, Strength.STRONG: 0.3}
GRIND_STEP = {Strength.MILD: 0.5, Strength.NORMAL: 1.0, Strength.STRONG: 2.0}


@dataclass(frozen=True)
class Setup:
    """Was die Maschine nicht weiß und der Besitzer angibt."""

    dose_g: float = 18.0
    roast: Roast | None = None
    finer_is_smaller: bool = True
    grind_step: float = 1.0


@dataclass(frozen=True)
class Room:
    """Raumklima; None, wenn es dafür keinen Sensor gibt."""

    temp_c: float | None = None
    humidity: float | None = None  # relative Luftfeuchte in Prozent


def room_shift(now: Room, then: Room) -> tuple[int, int]:
    """Ist es merklich feuchter (1) oder trockener (-1) und wärmer (1) oder kälter (-1)?"""

    def shift(a: float | None, b: float | None, enough: float) -> int:
        if a is None or b is None or abs(a - b) < enough:
            return 0
        return 1 if a > b else -1

    return (
        shift(now.humidity, then.humidity, HUMIDITY_SHIFT),
        shift(now.temp_c, then.temp_c, ROOM_SHIFT_C),
    )


@dataclass(frozen=True)
class Brew:
    """Ein Bezug mit den Angaben des Besitzers, so wie ihn die Regeln sehen."""

    metrics: ShotMetrics
    setup: Setup
    grind: float | None = None  # Einstellung der Mühle
    grinder: int | None = 1  # Mühle; None, wenn es sie nicht mehr gibt
    room: Room = Room()

    @property
    def unusable(self) -> Reason | None:
        """Warum die Regeln nicht passen; None, wenn sich der Bezug beurteilen lässt."""
        if not self.metrics.complete:
            return Reason.INCOMPLETE
        return Reason.NOT_ESPRESSO if self.ratio >= ESPRESSO_MAX_RATIO else None

    @property
    def window(self) -> Window:
        return WINDOWS[self.setup.roast]

    @property
    def stopped_early(self) -> bool:
        return self.metrics.weight_g < STOPPED_EARLY * self.metrics.target_weight_g

    @property
    def yield_g(self) -> float:
        """Das Gewicht ist nur berechnet, deshalb zählt das Ziel, solange es erreicht wurde."""
        m = self.metrics
        return m.weight_g if self.stopped_early else m.target_weight_g

    @property
    def ratio(self) -> float:
        return round(self.yield_g / self.setup.dose_g, 2)

    @property
    def grind_verdict(self) -> Grind:
        m = self.metrics
        if m.control is Control.PRESSURE:
            too_fine, too_coarse = self.window.flow
            if m.flow_ml_s < too_fine:
                return Grind.TOO_FINE
            return Grind.TOO_COARSE if m.flow_ml_s > too_coarse else Grind.FITS
        if m.control is Control.LIMIT or m.pressure_bar > MAX_PRESSURE_BAR:
            return Grind.TOO_FINE
        too_coarse, soft = self.window.pressure
        if m.pressure_bar < too_coarse:
            return Grind.TOO_COARSE
        return Grind.SOFT if m.pressure_bar < soft else Grind.FITS

    @property
    def far_off(self) -> bool:
        """So weit daneben, dass ein Schritt an der Mühle nicht reicht."""
        m = self.metrics
        if m.control is Control.FLOW:
            return m.pressure_bar < self.window.pressure[0] - FAR_OFF_BAR
        if m.control is Control.LIMIT:
            return m.flow_ml_s < FAR_OFF_FLOW * m.flow_target_ml_s
        too_fine, too_coarse = self.window.flow
        return m.flow_ml_s < FAR_OFF_FLOW * too_fine or m.flow_ml_s > too_coarse / FAR_OFF_FLOW

    @property
    def pressure_profile(self) -> bool:
        return self.metrics.control is Control.PRESSURE

    @property
    def high_pressure(self) -> bool:
        return not self.pressure_profile and self.metrics.pressure_bar >= HIGH_PRESSURE_BAR

    @property
    def long(self) -> bool:
        return self.ratio >= self.window.long

    @property
    def too_warm_by(self) -> float:
        return self.metrics.brew_temp_c - self.metrics.target_temp_c

    def same_profile(self, other: Brew) -> bool:
        """Gleiche Mühle, gleiches Profil, gleich viel Kaffee? Nur dann ist es vergleichbar."""
        a, b = self.metrics, other.metrics
        return (
            self.grinder == other.grinder
            and abs(self.setup.dose_g - other.setup.dose_g) <= SAME_DOSE_G
            and abs(a.pressure_target_bar - b.pressure_target_bar) <= SAME_PROFILE_BAR
            and abs(a.flow_target_ml_s - b.flow_target_ml_s) <= SAME_PROFILE_ML_S
        )

    def reground(self, other: Brew) -> bool:
        """Wurde dazwischen die Mühle verstellt?"""
        return None not in (self.grind, other.grind) and self.grind != other.grind


@dataclass(frozen=True)
class Change:
    """Ein Hebel, wenn möglich mit Zahlen. `size` ist die Schrittweite an der Mühle."""

    lever: Lever
    before: float | None = None
    after: float | None = None
    size: Strength = Strength.NORMAL


@dataclass(frozen=True)
class Advice:
    """Ein Vorschlag: normalerweise genau eine Änderung und eine Ausweichmöglichkeit."""

    reason: Reason
    changes: tuple[Change, ...] = ()
    alternative: Change | None = None
    last_good: Brew | None = None

    @property
    def primary(self) -> Change | None:
        return self.changes[0] if self.changes else None


@dataclass(frozen=True)
class Rating:
    """Frühere Rückmeldung zu denselben Bohnen und was daraufhin geraten wurde."""

    taste: Taste
    brew: Brew | None
    change: Change | None


# ---------------------------------------------------------------------- Regeln

# Hebel mit abweichender Schrittweite
_A_BIT_FINER = (Lever.FINER, -1)
_A_BIT_COARSER = (Lever.COARSER, -1)
_MUCH_COOLER = (Lever.COOLER, 1)
type _Hint = Lever | tuple[Lever, int]

# zu wenig gelöst
_WEAK = (Taste.SOUR, Taste.SOUR_AND_WATERY, Taste.SALTY, Taste.WATERY, Taste.FLAT)
_HARSH = (Taste.BITTER, Taste.BURNT, Taste.DRY)  # zu viel gelöst


@dataclass(frozen=True)
class _Rule:
    tastes: tuple[Taste, ...]
    applies: Callable[[Brew], bool]
    reason: Reason
    hints: tuple[_Hint, ...]


def _is(*verdicts: Grind) -> Callable[[Brew], bool]:
    return lambda b: b.grind_verdict in verdicts


_COARSE = _is(Grind.TOO_COARSE)
_FINE = _is(Grind.TOO_FINE)
_ALWAYS = lambda b: True  # noqa: E731

# Liegt es am Bezug selbst, ist das Rezept nicht schuld.
_MISHAPS = (
    _Rule(_WEAK, lambda b: b.too_warm_by <= -WRONG_TEMP_C, Reason.COLD, (Lever.FLUSH,)),
    _Rule(_HARSH, lambda b: b.too_warm_by >= WRONG_TEMP_C, Reason.HOT, (Lever.FLUSH,)),
    _Rule(
        (Taste.SOUR, Taste.SALTY, Taste.STRONG, Taste.SOUR_AND_BITTER),
        lambda b: b.stopped_early and not _FINE(b), Reason.STOPPED_EARLY, (Lever.FULL_SHOT,),
    ),
)

_RULES = (
    # sauer
    _Rule((Taste.SOUR,), lambda b: _COARSE(b) and b.pressure_profile,
          Reason.GRIND, (Lever.FINER, Lever.MORE_COFFEE)),
    _Rule((Taste.SOUR,), _COARSE, Reason.GRIND, (Lever.FINER, Lever.MORE_YIELD)),
    _Rule((Taste.SOUR,), _FINE, Reason.GRIND, (Lever.COARSER, Lever.MORE_YIELD)),
    _Rule((Taste.SOUR, Taste.SALTY), lambda b: not b.long and b.grind_verdict is Grind.SOFT,
          Reason.GRIND, (Lever.FINER, Lever.MORE_YIELD)),
    _Rule((Taste.SOUR,), lambda b: not b.long, Reason.GRIND, (Lever.MORE_YIELD, Lever.HOTTER)),
    _Rule((Taste.SOUR,), lambda b: not b.pressure_profile and not b.high_pressure,
          Reason.LONG, (_A_BIT_FINER, Lever.HOTTER)),
    _Rule((Taste.SOUR,), _ALWAYS, Reason.LONG, (Lever.HOTTER, Lever.PUCK)),
    # bitter
    _Rule((Taste.BITTER,), lambda b: _FINE(b) and b.pressure_profile,
          Reason.GRIND, (Lever.COARSER, Lever.LESS_YIELD)),
    _Rule((Taste.BITTER,), _FINE, Reason.GRIND, (Lever.COARSER, Lever.COOLER)),
    _Rule((Taste.BITTER,), lambda b: b.long, Reason.LONG, (Lever.LESS_YIELD, Lever.COOLER)),
    _Rule((Taste.BITTER,), lambda b: _COARSE(b) and b.pressure_profile,
          Reason.NOT_OVEREXTRACTED, (Lever.PUCK, Lever.COOLER)),
    _Rule((Taste.BITTER,), _COARSE, Reason.NOT_OVEREXTRACTED, (Lever.COOLER, Lever.CLEAN)),
    _Rule((Taste.BITTER,), lambda b: b.setup.roast is Roast.DARK,
          Reason.DARK, (_MUCH_COOLER, _A_BIT_COARSER)),
    _Rule((Taste.BITTER,), lambda b: b.high_pressure,
          Reason.GRIND, (_A_BIT_COARSER, Lever.COOLER)),
    _Rule((Taste.BITTER,), _ALWAYS, Reason.GRIND, (Lever.COOLER, _A_BIT_COARSER)),
    # verbrannt
    _Rule((Taste.BURNT,), _FINE, Reason.GRIND, (Lever.COARSER, _MUCH_COOLER)),
    _Rule((Taste.BURNT,), lambda b: b.metrics.target_temp_c >= 91,
          Reason.BURNT, (_MUCH_COOLER, Lever.LESS_YIELD)),
    _Rule((Taste.BURNT,), lambda b: b.ratio > 1.7,
          Reason.ALREADY_COOL, (Lever.LESS_YIELD, Lever.COOLER)),
    _Rule((Taste.BURNT,), _ALWAYS, Reason.DATA_FITS, (Lever.CLEAN, Lever.BEANS)),
    # wässrig
    _Rule((Taste.WATERY,), lambda b: _COARSE(b) and b.pressure_profile,
          Reason.GRIND, (Lever.FINER, Lever.MORE_COFFEE)),
    _Rule((Taste.WATERY,), lambda b: _COARSE(b) and b.ratio >= b.window.thin,
          Reason.GRIND, (Lever.FINER, Lever.LESS_YIELD)),
    _Rule((Taste.WATERY,), _COARSE, Reason.GRIND, (Lever.FINER, Lever.MORE_COFFEE)),
    _Rule((Taste.WATERY,), _FINE, Reason.GRIND, (Lever.COARSER, Lever.PUCK)),
    _Rule((Taste.WATERY,), lambda b: b.ratio >= b.window.thin,
          Reason.THIN, (Lever.LESS_YIELD, Lever.MORE_COFFEE)),
    _Rule((Taste.WATERY,), _is(Grind.SOFT), Reason.GRIND, (_A_BIT_FINER, Lever.MORE_COFFEE)),
    _Rule((Taste.WATERY,), _ALWAYS, Reason.DATA_FITS, (Lever.WEIGH, Lever.MORE_COFFEE)),
    # zu stark
    _Rule((Taste.STRONG,), _FINE, Reason.GRIND, (Lever.COARSER, Lever.MORE_YIELD)),
    _Rule((Taste.STRONG,), lambda b: not b.long, Reason.RATIO, (Lever.MORE_YIELD, Lever.DILUTE)),
    _Rule((Taste.STRONG,), _ALWAYS, Reason.LONG, (Lever.LESS_COFFEE, Lever.DILUTE)),
    # salzig
    _Rule((Taste.SALTY,), _COARSE, Reason.GRIND, (Lever.FINER, Lever.MORE_YIELD)),
    _Rule((Taste.SALTY,), _FINE, Reason.GRIND, (Lever.COARSER, Lever.MORE_YIELD)),
    _Rule((Taste.SALTY,), lambda b: not b.long, Reason.GRIND, (Lever.MORE_YIELD, Lever.HOTTER)),
    _Rule((Taste.SALTY,), _ALWAYS, Reason.DATA_FITS, (Lever.WATER, Lever.HOTTER)),
    # trocken, pelzig
    _Rule((Taste.DRY,), _FINE, Reason.GRIND, (Lever.COARSER, Lever.PUCK)),
    _Rule((Taste.DRY,), lambda b: b.metrics.pressure_drop_bar > CHANNEL_BAR,
          Reason.CHANNEL, (Lever.COARSER, Lever.PUCK)),
    _Rule((Taste.DRY,), lambda b: b.long, Reason.LONG, (Lever.LESS_YIELD, _A_BIT_COARSER)),
    _Rule((Taste.DRY,), lambda b: not b.pressure_profile and not _COARSE(b),
          Reason.GRIND, (_A_BIT_COARSER, Lever.PUCK)),
    _Rule((Taste.DRY,), _ALWAYS, Reason.UNEVEN, (Lever.PUCK, _A_BIT_COARSER)),
    # fad
    _Rule((Taste.FLAT,), _is(Grind.TOO_COARSE, Grind.SOFT),
          Reason.GRIND, (Lever.FINER, Lever.MORE_COFFEE)),
    _Rule((Taste.FLAT,), _FINE, Reason.GRIND, (Lever.COARSER, Lever.PUCK)),
    _Rule((Taste.FLAT,), lambda b: b.long, Reason.THIN, (Lever.LESS_YIELD, Lever.MORE_COFFEE)),
    _Rule((Taste.FLAT,), _ALWAYS, Reason.DATA_FITS, (Lever.BEANS, Lever.HOTTER)),
    # sauer und bitter zugleich
    _Rule((Taste.SOUR_AND_BITTER,), _FINE, Reason.GRIND, (Lever.COARSER, Lever.PUCK)),
    _Rule((Taste.SOUR_AND_BITTER,), lambda b: b.metrics.pressure_drop_bar > CHANNEL_BAR,
          Reason.CHANNEL, (Lever.PUCK, _A_BIT_COARSER)),
    _Rule((Taste.SOUR_AND_BITTER,), lambda b: b.ratio < DENSE_RATIO and not _COARSE(b),
          Reason.DENSE, (Lever.MORE_YIELD, Lever.PUCK)),
    _Rule((Taste.SOUR_AND_BITTER,), _ALWAYS, Reason.UNEVEN, (Lever.PUCK, _A_BIT_COARSER)),
    # sauer und dünn zugleich: Mehr oder weniger Wasser bessert nur eines davon.
    _Rule((Taste.SOUR_AND_WATERY,), _FINE, Reason.GRIND, (Lever.COARSER, Lever.PUCK)),
    _Rule((Taste.SOUR_AND_WATERY,), _ALWAYS, Reason.GRIND, (Lever.FINER, Lever.HOTTER)),
)

# Was noch bleibt, wenn die Hebel einer Regel an ihre Grenzen stoßen
_FALLBACK: dict[Taste, tuple[_Hint, ...]] = {
    Taste.SOUR: (Lever.MORE_YIELD, Lever.HOTTER, _A_BIT_FINER, Lever.PUCK, Lever.BEANS),
    Taste.BITTER: (Lever.COOLER, _A_BIT_COARSER, Lever.LESS_YIELD, Lever.CLEAN, Lever.BEANS),
    Taste.BURNT: (Lever.COOLER, Lever.CLEAN, Lever.BEANS),
    Taste.WATERY: (Lever.MORE_COFFEE, Lever.WEIGH, Lever.BEANS),
    Taste.STRONG: (Lever.DILUTE, Lever.LESS_COFFEE),
    Taste.SALTY: (Lever.HOTTER, Lever.WATER, Lever.BEANS),
    Taste.DRY: (Lever.PUCK, Lever.BEANS),
    Taste.FLAT: (Lever.BEANS, Lever.HOTTER),
    Taste.SOUR_AND_BITTER: (Lever.PUCK, Lever.BEANS),
    Taste.SOUR_AND_WATERY: (Lever.HOTTER, Lever.MORE_COFFEE, Lever.PUCK, Lever.BEANS),
}

# Ohne brauchbaren Bezug: die Faustregel
_GENERAL: dict[Taste, tuple[Lever, Lever]] = {
    Taste.SOUR: (Lever.FINER, Lever.HOTTER),
    Taste.BITTER: (Lever.COARSER, Lever.COOLER),
    Taste.BURNT: (Lever.COOLER, Lever.COARSER),
    Taste.WATERY: (Lever.FINER, Lever.LESS_YIELD),
    Taste.STRONG: (Lever.MORE_YIELD, Lever.DILUTE),
    Taste.SALTY: (Lever.FINER, Lever.MORE_YIELD),
    Taste.DRY: (Lever.COARSER, Lever.PUCK),
    Taste.FLAT: (Lever.FINER, Lever.BEANS),
    Taste.SOUR_AND_BITTER: (Lever.PUCK, Lever.COARSER),
    Taste.SOUR_AND_WATERY: (Lever.FINER, Lever.HOTTER),
}


# ---------------------------------------------------------------------- Vorschlag


def advise(
    taste: Taste,
    brew: Brew | None,
    strength: Strength = Strength.NORMAL,
    history: Sequence[Rating] = (),
) -> Advice:
    """Vorschlag zum letzten Bezug. `history` sind frühere Rückmeldungen zu denselben Bohnen."""
    if taste is Taste.GOOD:
        return Advice(Reason.GOOD)
    if brew is None or (reason := brew.unusable) is not None:
        primary, alternative = (Change(lever) for lever in _GENERAL[taste])
        return Advice(Reason.NO_SHOT if brew is None else reason, (primary,), alternative)

    if (rule := _match(_MISHAPS, taste, brew)) is not None:
        return Advice(rule.reason, tuple(Change(lever) for lever in rule.hints))
    if (advice := _back_to_last_good(taste, brew, history)) is not None:
        return advice

    rule = _match(_RULES, taste, brew)
    changes: list[Change] = []
    for hint in (*rule.hints, *_FALLBACK[taste]):
        lever, shift = hint if isinstance(hint, tuple) else (hint, 0)
        change = _change(lever, brew, strength + shift, history)
        if change is not None and all(change.lever not in c.lever.group for c in changes):
            changes.append(change)
        if len(changes) == 2:
            break
    primary, alternative, *_ = (*changes, None, None)
    if primary is None or _stuck(brew, history):
        other = next((change for change in changes if change.lever is not Lever.BEANS), None)
        return Advice(Reason.STUCK, (Change(Lever.BEANS),), other)
    return Advice(rule.reason, (primary,), alternative)


def check(brew: Brew, history: Sequence[Rating] = ()) -> Advice:
    """Einschätzung des Mahlgrads, solange es noch keine Rückmeldung zum Geschmack gibt."""
    if (reason := brew.unusable) is not None:
        return Advice(reason)

    reason, lever = Reason.GRIND, None
    good, _ = _reference(brew, history)
    if good is not None and not brew.reground(good):
        lever = _drift(brew, good)
        reason = Reason.LAST_GOOD_DRIFT if lever else Reason.AS_GOOD
    elif _COARSE(brew):
        lever = Lever.FINER
    elif _FINE(brew):
        lever = Lever.COARSER
    change = _change(lever, brew, Strength.NORMAL, history) if lever else None
    return Advice(reason, (change,) if change else (), last_good=good)


def last_good(history: Sequence[Rating]) -> Brew | None:
    """Der letzte gute Bezug mit diesen Bohnen, sofern er seither nicht enttäuscht hat."""
    brew = next(
        (
            r.brew
            for r in reversed(history)
            if r.taste is Taste.GOOD and r.brew is not None and r.brew.unusable is None
        ),
        None,
    )
    return brew and _reference(brew, history)[0]


def _match(rules: Iterable[_Rule], taste: Taste, brew: Brew) -> _Rule | None:
    return next((r for r in rules if taste in r.tastes and r.applies(brew)), None)


def _stuck(brew: Brew, history: Sequence[Rating]) -> bool:
    """Mehrere Vorschläge ohne Erfolg, obwohl der Mahlgrad stimmt: an den Bohnen suchen."""
    return (
        len(_since_good(history)) >= MAX_MISSES
        and brew.grind_verdict in (Grind.FITS, Grind.SOFT)
        and _change(Lever.BEANS, brew, Strength.NORMAL, history) is not None
    )


def _since_good(history: Sequence[Rating]) -> list[Rating]:
    last = max((i for i, r in enumerate(history) if r.taste is Taste.GOOD), default=-1)
    return list(history[last + 1 :])


def _back_to_last_good(taste: Taste, brew: Brew, history: Sequence[Rating]) -> Advice | None:
    """War ein Bezug mit diesem Profil schon gut, ist der Weg dorthin zurück der beste Rat."""
    good, complaints = _reference(brew, history)
    if good is None:
        return None

    # Störte es mit den alten Einstellungen inzwischen auch, hülfen sie nicht.
    changes = _differences(brew, good)
    if changes and all(_differences(other, good) for other in complaints):
        return Advice(Reason.LAST_GOOD_SETTINGS, changes, last_good=good)

    lever = None if brew.reground(good) else _drift(brew, good)
    if (lever is Lever.FINER and taste in _WEAK) or (
        lever is Lever.COARSER and taste in (*_HARSH, Taste.SOUR_AND_BITTER)
    ):
        if (change := _change(lever, brew, Strength.NORMAL, history)) is not None:
            return Advice(Reason.LAST_GOOD_DRIFT, (change,), last_good=good)
    return None


def _reference(brew: Brew, history: Sequence[Rating]) -> tuple[Brew | None, list[Brew]]:
    """Der letzte gute Bezug mit diesem Profil und die Bezüge, die seither gestört haben.

    Störte seither auch ein gleicher Bezug, ist der gute keine Vorlage mehr.
    """
    good: Brew | None = None
    complaints: list[Brew] = []
    for rating in history:
        other = rating.brew
        if other is None or other.unusable is not None or not other.same_profile(brew):
            continue
        if rating.taste is Taste.GOOD:
            good, complaints = other, []
        elif good is not None and not _differences(other, good) and _drift(other, good) is None:
            good = None
        else:
            complaints.append(other)
    return good, complaints


def _differences(brew: Brew, good: Brew) -> tuple[Change, ...]:
    """Welche Einstellungen müsste man ändern, um wieder beim guten Bezug zu landen?"""
    changes = []
    before, after = brew.metrics.target_weight_g, good.metrics.target_weight_g
    if abs(after - before) >= MIN_YIELD_G:
        changes.append(Change(Lever.MORE_YIELD if after > before else Lever.LESS_YIELD, before, after))
    before, after = brew.metrics.target_temp_c, good.metrics.target_temp_c
    if abs(after - before) >= MIN_TEMP_C:
        changes.append(Change(Lever.HOTTER if after > before else Lever.COOLER, before, after))
    if brew.reground(good):
        finer = (good.grind < brew.grind) is brew.setup.finer_is_smaller
        changes.append(Change(Lever.FINER if finer else Lever.COARSER, brew.grind, good.grind))
    return tuple(changes)


def _drift(brew: Brew, good: Brew) -> Lever | None:
    """Bremst das Pulver anders als beim guten Bezug? Dann der Hebel, der es ausgleicht."""
    now, then = brew.metrics, good.metrics
    if brew.pressure_profile:
        thinner = now.flow_ml_s >= DRIFT_FLOW * then.flow_ml_s
        thicker = now.flow_ml_s * DRIFT_FLOW <= then.flow_ml_s
    else:
        thinner = now.pressure_bar <= then.pressure_bar - DRIFT_BAR
        thicker = now.pressure_bar >= then.pressure_bar + DRIFT_BAR
    if thinner:
        return Lever.FINER
    return Lever.COARSER if thicker else None


def humidity_explains(brew: Brew, good: Brew) -> bool:
    """Passt die Luftfeuchte zum anderen Durchlauf? Feuchtes Pulver bremst nach der Faustregel."""
    humidity, _ = room_shift(brew.room, good.room)
    return humidity != 0 and _drift(brew, good) is (Lever.COARSER if humidity > 0 else Lever.FINER)


def _change(lever: Lever, brew: Brew, strength: int, history: Sequence[Rating]) -> Change | None:
    """Den Hebel mit Zahlen versehen; None, wenn er ausgereizt ist."""
    if lever in _ONLY_ONCE and any(r.change is not None and r.change.lever is lever for r in history):
        return None
    if _tried_twice(lever, brew, history):
        return None
    same = _recommended(brew, history)
    # Bezüge, nach denen schon das Gegenteil nötig war
    too_far = [other for other, change in same if change.lever is lever.opposite]
    match lever:
        case Lever.HOTTER | Lever.COOLER:
            return _temperature(lever, brew, strength, too_far)
        case Lever.MORE_YIELD | Lever.LESS_YIELD:
            return _yield(lever, brew, _size(strength), too_far)
        case Lever.FINER | Lever.COARSER:
            just_reversed = bool(same) and same[-1][1].lever is lever.opposite
            size = _size(strength + 1 if brew.far_off else strength)
            return _grind(lever, brew, size, too_far, just_reversed)
    return Change(lever)


def _recommended(brew: Brew, history: Sequence[Rating]) -> list[tuple[Brew, Change]]:
    """Bisherige Bezüge mit diesem Profil und was danach geraten wurde."""
    return [
        (r.brew, r.change)
        for r in history
        if r.brew is not None and r.change is not None and r.brew.same_profile(brew)
    ]


def _tried_twice(lever: Lever, brew: Brew, history: Sequence[Rating]) -> bool:
    """Zwei Schritte in dieselbe Richtung haben nicht geholfen, also hilft auch kein dritter."""
    if (lever is Lever.FINER and _COARSE(brew)) or (lever is Lever.COARSER and _FINE(brew)):
        return False  # Der Mahlgrad ist erst dran, wenn er messbar passt.
    last = _recommended(brew, _since_good(history))[-2:]
    shots = [*(other for other, _ in last), brew]
    return (
        len(last) == 2
        and all(change.lever is lever for _, change in last)
        and all(_followed(lever, before, after) for before, after in pairwise(shots))
    )


def _followed(lever: Lever, before: Brew, after: Brew) -> bool:
    """Wurde der Vorschlag beim nächsten Bezug umgesetzt?"""
    a, b = before.metrics, after.metrics
    match lever:
        case Lever.MORE_YIELD | Lever.LESS_YIELD:
            delta = after.yield_g - before.yield_g
        case Lever.HOTTER | Lever.COOLER:
            delta = b.target_temp_c - a.target_temp_c
        case Lever.FINER | Lever.COARSER if after.pressure_profile:
            delta = a.flow_ml_s - b.flow_ml_s
        case Lever.FINER | Lever.COARSER:
            delta = b.pressure_bar - a.pressure_bar
        case _:
            return False
    return delta > 0 if lever in (Lever.MORE_YIELD, Lever.HOTTER, Lever.FINER) else delta < 0


def _size(strength: int) -> Strength:
    return Strength(max(-1, min(1, strength)))


def _temperature(lever: Lever, brew: Brew, strength: int, too_far: list[Brew]) -> Change | None:
    before = brew.metrics.target_temp_c
    low, high = brew.window.temp
    step = TEMP_STEP_C + strength
    full = min(before + step, high) if lever is Lever.HOTTER else max(before - step, low)
    if _moved(lever, before, full) < min(step, TEMP_STEP_C):
        return None  # kaum noch Platz: Das ginge in der Schwankung der Maschine unter.
    after = round(_meet(before, full, (b.metrics.target_temp_c for b in too_far)))
    return Change(lever, before, after) if _moved(lever, before, after) >= MIN_TEMP_C else None


def _yield(lever: Lever, brew: Brew, size: Strength, too_far: list[Brew]) -> Change | None:
    if lever is Lever.MORE_YIELD and (brew.stopped_early or brew.ratio < EMPTY_RATIO):
        return Change(Lever.FULL_SHOT)  # Mehr ist ja schon eingestellt.
    before, dose = brew.yield_g, brew.setup.dose_g
    low, high = brew.window.ratio
    step = max(brew.ratio * YIELD_STEP[size], MIN_RATIO_STEP[size])
    if lever is Lever.MORE_YIELD:
        full = min(max(brew.ratio + step, MIN_RATIO), high)
    else:
        full = max(brew.ratio - step, low)
    if _moved(lever, brew.ratio, full) < 0.75 * MIN_RATIO_STEP[min(size, Strength.NORMAL)]:
        return None  # kaum noch Platz: Das wären keine 3 g.
    after = _meet(before, full * dose, (b.yield_g for b in too_far))
    after = round(after / dose, 1) * dose  # die App stellt das Brühverhältnis ein
    if _moved(lever, before, after) < MIN_YIELD_G:
        return None
    return Change(lever, brew.metrics.target_weight_g, after)


def _moved(lever: Lever, before: float, after: float) -> float:
    """Wie weit geht es in die Richtung des Hebels? Gerundet, damit 0,2 auch 0,2 ist."""
    up = lever in (Lever.MORE_YIELD, Lever.HOTTER)
    return round(after - before if up else before - after, 3)


def _grind(
    lever: Lever, brew: Brew, size: Strength, too_far: list[Brew], just_reversed: bool
) -> Change | None:
    verdict = brew.grind_verdict
    pressure = brew.metrics.pressure_bar
    if lever is Lever.FINER:
        at_limit = pressure + GRIND_STEP_BAR > MAX_PRESSURE_BAR
        blocked = verdict is Grind.TOO_FINE or (at_limit and not brew.pressure_profile)
    else:
        at_limit = pressure - GRIND_STEP_BAR < brew.window.pressure[0]
        blocked = verdict is Grind.TOO_COARSE or (at_limit and not brew.pressure_profile)
    if blocked:
        return None

    before, setup = brew.grind, brew.setup
    if before is None:  # keine Zahlen von der Mühle
        return Change(lever, size=Strength.MILD if just_reversed else size)
    smaller = (lever is Lever.FINER) is setup.finer_is_smaller
    step = setup.grind_step * GRIND_STEP[size]
    full = max(0.0, before - step) if smaller else before + step
    target = _meet(before, full, (b.grind for b in too_far if b.grind is not None))
    after = round(target, 2)
    if abs(after - before) < setup.grind_step / 4:
        return None
    return Change(lever, before, after, size if target == full else Strength.MILD)


def _meet(before: float, after: float, too_far: Iterable[float]) -> float:
    """Nicht bis zu einem Wert gehen, an dem schon das Gegenteil störte, sondern in die Mitte."""
    low, high = sorted((before, after))
    between = [value for value in too_far if low <= value <= high and value != before]
    if not between:
        return after
    return (before + min(between, key=lambda value: abs(value - before))) / 2
