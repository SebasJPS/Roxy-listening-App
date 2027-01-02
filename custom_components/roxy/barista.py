"""Der Barista: merkt sich Bezüge, Bohnen und Rückmeldungen und gibt dazu den passenden Rat.

Er ist die eine Stelle für alle Wege: Sprache, Auswahlfelder, Sensor und Karte zeigen denselben
Stand. Gespeichert werden nur Messwerte und Eingaben, der Rat wird daraus jedes Mal neu abgeleitet.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime, timedelta
from difflib import get_close_matches
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import phrases
from .advice import (
    Advice,
    Brew,
    Change,
    Lever,
    Rating,
    Roast,
    Room,
    Setup,
    Strength,
    Taste,
    advise,
    check,
    last_good,
    room_shift,
)
from .analysis import ShotMetrics, analyse
from .const import CONF_DOSE, CONF_FINER_IS_SMALLER, CONF_GRIND_STEP, DOMAIN
from .protocol import ShotResult
from .room import RoomSensors

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
SAVE_DELAY_S = 5.0
MAX_SHOTS = 100
MAX_FEEDBACK = 20  # ältere Rückmeldungen sagen über diese Bohnen nichts mehr
CURVE_POINTS = 100
MAX_NAME = 40
MAX_NOTE = 1000
SIMILAR = 0.75  # so ähnlich muss ein gesprochener Name dem gespeicherten sein
RECENT = timedelta(minutes=30)  # danach könnte ein anderer Kaffee gemeint sein


class NameTaken(ValueError):
    """Andere Bohnen oder eine andere Mühle heißen schon so."""


@dataclass(frozen=True)
class Profile:
    """Eine Zubereitung dieser Bohnen mit eigenem Siebgewicht und Mahlgrad je Mühle."""

    id: int
    name: str | None = None
    dose_g: float | None = None
    grinds: dict[int, float] = field(default_factory=dict)

    def label(self, language: str) -> str:
        return self.name or ("Standard" if language.startswith("de") else "Default")


@dataclass(frozen=True)
class Beans:
    """Bohnen mit ihren Brühprofilen. Die Röstung gilt für alle Profile."""

    id: int
    name: str | None = None
    roast: Roast | None = None
    profiles: tuple[Profile, ...] = field(default_factory=lambda: (Profile(1),))
    selected: int = 1

    def profile(self, profile_id: int | None = None) -> Profile:
        wanted = self.selected if profile_id is None else profile_id
        for profile in self.profiles:
            if profile.id == wanted:
                return profile
        raise KeyError(wanted)

    def as_dict(self) -> dict[str, Any]:
        return {
            **vars(self),
            "profiles": [
                {**vars(p), "grinds": {str(key): v for key, v in p.grinds.items()}}
                for p in self.profiles
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Beans:
        data = dict(data)
        if "grind" in data:  # bis 0.3.1 gab es nur eine Mühle
            grind = data.pop("grind")
            data["grinds"] = {} if grind is None else {1: grind}
        if "profiles" not in data:  # bis 0.5.0 ein Mahlgrad je Bohne und Mühle
            data["profiles"] = [{"id": 1, "grinds": data.pop("grinds")}]
        data["profiles"] = tuple(
            Profile(**{**p, "grinds": {int(k): v for k, v in p["grinds"].items()}})
            for p in data["profiles"]
        )
        data["roast"] = data["roast"] and Roast(data["roast"])
        beans = cls(**data)
        beans.profile()  # Auswahl prüfen
        return beans


@dataclass(frozen=True)
class Grinder:
    """Eine Mühle. Ohne eigene Angaben gelten die aus den Einstellungen."""

    id: int
    name: str | None = None
    grind: float | None = None  # so steht sie
    grind_step: float | None = None
    finer_is_smaller: bool | None = None


@dataclass(frozen=True)
class Selection:
    """Stand beim Pumpenstart. Eine spätere Auswahl ist für die nächste Tasse."""

    beans: int
    profile: int
    grinder: int
    grind: float | None
    dose_g: float | None
    prepared: object | None


@dataclass(frozen=True)
class Shot:
    """Ein Bezug mit allem, was damals galt.

    Die Röstung steht bei den Bohnen: Sie ändert sich nicht, sie wird höchstens berichtigt.
    """

    id: int
    beans: int
    at: datetime
    metrics: ShotMetrics
    curve: dict[str, list[float]]
    grind: float | None  # Einstellung der Mühle
    dose_g: float | None  # None: noch nichts angegeben
    taste: Taste | None = None
    strength: Strength = Strength.NORMAL
    change: Change | None = None  # was vor dem nächsten Bezug geraten wurde
    grinder: int | None = 1  # None: Die Mühle gibt es nicht mehr.
    room: Room = Room()  # Raumklima während des Bezugs
    saved: bool = False  # bleibt, bis ihn jemand löscht
    name: str | None = None
    note: str | None = None
    profile: int = 1
    confirmed: bool = True  # Altbestand ist schon zugeordnet

    def as_dict(self) -> dict[str, Any]:
        return {
            **vars(self),  # die Kurve bleibt dieselbe Liste, asdict würde sie kopieren
            "at": self.at.isoformat(),
            "metrics": self.metrics.as_dict(),
            "change": self.change and asdict(self.change),
            "room": asdict(self.room),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Shot:
        change = data["change"]
        return cls(
            **{
                **data,
                "at": datetime.fromisoformat(data["at"]),
                "metrics": ShotMetrics.from_dict(data["metrics"]),
                "taste": data["taste"] and Taste(data["taste"]),
                "strength": Strength(data["strength"]),
                "change": change
                and Change(
                    lever=Lever(change["lever"]),
                    before=change["before"],
                    after=change["after"],
                    size=Strength(change["size"]),
                ),
                "room": Room(**data.get("room", {})),
            }
        )


@callback
def async_current_barista(hass: HomeAssistant) -> Barista | None:
    """Der Barista der Maschine, die zuletzt Kaffee gemacht hat; None, wenn keine bereit ist."""
    return max(
        (e.runtime_data.barista for e in hass.config_entries.async_loaded_entries(DOMAIN)),
        key=lambda barista: barista.last_shot_at or datetime.min.replace(tzinfo=UTC),
        default=None,
    )


class Barista:
    """Bezüge, Bohnen und Rückmeldungen einer Maschine."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self._entry = entry
        self.room = RoomSensors(hass, entry)
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._listeners: list[CALLBACK_TYPE] = []
        self.shots: list[Shot] = []  # der neueste zuletzt
        self.beans: list[Beans] = [Beans(1)]
        self._current = 1  # Bohnen in der Mühle
        self.grinders: list[Grinder] = [Grinder(1)]
        self._grinder = 1  # Mühle, die gerade benutzt wird
        self._repeat: int | None = None  # Bezug, der als Nächstes wiederholt wird
        self._notice = (0, 0)  # was am Raum anders ist, damit die Texte rechtzeitig wechseln
        self._next_shot = 1
        self._prepared: object | None = None  # Marke für genau eine ausdrückliche Vorauswahl
        self._assignment: tuple[Shot, Shot] | None = None  # vor und nach der letzten Direktwahl
        self.started: Selection | None = None
        # Rückmeldung, bevor es überhaupt einen Bezug gibt
        self._taste: Taste | None = None
        self._strength = Strength.NORMAL

    # ------------------------------------------------------------------ Was er weiß

    @property
    def last_shot(self) -> Shot | None:
        return self.shots[-1] if self.shots else None

    @property
    def last_shot_at(self) -> datetime | None:
        return self.last_shot and self.last_shot.at

    @property
    def taste(self) -> Taste | None:
        """Wie der letzte Bezug geschmeckt hat."""
        return self.last_shot.taste if self.last_shot else self._taste

    @property
    def strength(self) -> Strength:
        return self.last_shot.strength if self.last_shot else self._strength

    @property
    def current(self) -> Beans:
        """Die Bohnen in der Mühle."""
        return self._beans(self._current)

    @property
    def profile(self) -> Profile:
        return self.current.profile()

    @property
    def prepared(self) -> bool:
        return self._prepared is not None

    @property
    def grinder(self) -> Grinder:
        """Die Mühle, die gerade benutzt wird."""
        return self._mill(self._grinder)

    @property
    def grind(self) -> float | None:
        """Aktuelle Einstellung der Mühle."""
        # Bei mehreren Profilen wäre der Mahlgrad des anderen Rezepts irreführend.
        fallback = self.grinder.grind if len(self.current.profiles) == 1 else None
        return self.profile.grinds.get(self._grinder, fallback)

    @property
    def repeating(self) -> Shot | None:
        """Der Bezug, der als Nächstes wiederholt werden soll."""
        return next((shot for shot in self.shots if shot.id == self._repeat), None)

    @property
    def roast(self) -> Roast | None:
        return self.current.roast

    @property
    def history(self) -> list[Rating]:
        """Frühere Rückmeldungen zu den Bohnen in der Mühle."""
        shots = self.shots if self._moved_on else self.shots[:-1]
        return self._ratings(self._current, self.profile.id, self._grinder, shots)

    @property
    def _moved_on(self) -> bool:
        """Sind seit dem letzten Bezug andere Bohnen oder eine andere Mühle dran?"""
        last = self.last_shot
        return last is not None and (last.beans, last.profile, last.grinder) != (
            self._current, self.profile.id, self._grinder
        )

    def name(self, beans: Beans, language: str) -> str:
        return beans.name or phrases.say("beans", language, id=beans.id)

    def grinder_name(self, grinder: Grinder, language: str) -> str:
        return grinder.name or phrases.say("grinder", language, id=grinder.id)

    def _said_grinder(self, grinder_id: int | None, language: str) -> phrases.Mill | None:
        """Die Mühle für einen Satz. Wer nur eine hat, muss nichts von ihr hören."""
        if grinder_id is None or len(self.grinders) < 2:
            return None
        grinder = self._mill(grinder_id)
        return phrases.Mill(self.grinder_name(grinder, language), grinder.name is not None)

    def combination(self, beans_id: int, profile_id: int, language: str) -> str:
        beans = self._beans(beans_id)
        profile = beans.profile(profile_id)
        name = self.name(beans, language)
        if profile.name or len(beans.profiles) > 1:
            return f"{name} · {profile.label(language)}"
        return name

    def _said_beans(
        self, beans_id: int, profile_id: int, grinder_id: int | None, language: str
    ) -> str:
        """Bohnen und, wenn es mehrere gibt, die Mühle dazu."""
        name = self.combination(beans_id, profile_id, language)
        mill = self._said_grinder(grinder_id, language)
        return mill.say("beans_from", language, beans=name) if mill else name

    def find_beans(self, name: str) -> Beans | None:
        """Bohnen nach ihrem Namen suchen, wie ihn die Spracherkennung verstanden hat."""
        said = name.strip().casefold()
        names = {
            self.name(beans, language).casefold(): beans
            for beans in self.beans
            for language in ("en", "de")
        }
        if said in names:
            return names[said]
        words = set(said.split())
        parts = [beans for known, beans in names.items() if words and words <= set(known.split())]
        if len({beans.id for beans in parts}) == 1:
            return parts[0]
        # „Bohnen 1“ und „Bohnen 2“ sind sich ähnlich, aber nicht dasselbe.
        named = [known for known, beans in names.items() if beans.name is not None]
        similar = get_close_matches(said, named, n=1, cutoff=SIMILAR)
        return names[similar[0]] if similar else None

    def shot(self, shot_id: int) -> Shot:
        return self.shots[self._index(shot_id)]

    def shots_with(
        self, beans_id: int, grinder_id: int | None = None, profile: int | None = None
    ) -> list[Shot]:
        """Bezüge mit diesen Bohnen, optional eingegrenzt auf Mühle und Profil."""
        return [
            shot
            for shot in self.shots
            if shot.beans == beans_id
            and grinder_id in (None, shot.grinder)
            and profile in (None, shot.profile)
        ]

    @property
    def setup(self) -> Setup:
        """Was heute eingestellt ist."""
        setup = self.setup_of(self._grinder)
        return replace(setup, dose_g=self.profile.dose_g) if self.profile.dose_g else setup

    def setup_of(self, grinder_id: int | None) -> Setup:
        """Einstellungen mit den Angaben zu einer Mühle."""
        options = self._entry.options
        given = {
            key: options[key]
            for key in (CONF_DOSE, CONF_FINER_IS_SMALLER, CONF_GRIND_STEP)
            if key in options
        }
        if grinder_id is not None:
            grinder = self._mill(grinder_id)
            own = {
                CONF_GRIND_STEP: grinder.grind_step,
                CONF_FINER_IS_SMALLER: grinder.finer_is_smaller,
            }
            given |= {key: value for key, value in own.items() if value is not None}
        return Setup(roast=self.roast, **given)

    def brew(self, shot: Shot) -> Brew:
        """Der Bezug, wie ihn die Regeln sehen."""
        setup = replace(self.setup_of(shot.grinder), roast=self._beans(shot.beans).roast)
        if shot.dose_g is not None:
            setup = replace(setup, dose_g=shot.dose_g)
        return Brew(shot.metrics, setup, shot.grind, shot.grinder, shot.room)

    def _recipe(self, shot: Shot) -> Brew:
        """Zum Wiederholen. Der Mahlgrad einer Mühle, die es nicht mehr gibt, hilft nicht."""
        brew = self.brew(shot)
        return brew if shot.grinder is not None else replace(brew, grind=None)

    def good_shot(
        self, beans_id: int, grinder_id: int | None = None, profile: int | None = None
    ) -> Shot | None:
        """Nur die Vorlage zum jeweiligen Profil verwenden."""
        shots = self.shots_with(beans_id, grinder_id, self._beans(beans_id).profile(profile).id)
        good = last_good(self._rated(shots))
        rated = [s for s in reversed(shots) if s.taste is Taste.GOOD]
        return next((s for s in rated if good and self.brew(s) == good), None)

    def _beans(self, beans_id: int) -> Beans:
        for beans in self.beans:
            if beans.id == beans_id:
                return beans
        raise KeyError(beans_id)

    def _mill(self, grinder_id: int) -> Grinder:
        for grinder in self.grinders:
            if grinder.id == grinder_id:
                return grinder
        raise KeyError(grinder_id)

    def _index(self, shot_id: int) -> int:
        for index, shot in enumerate(self.shots):
            if shot.id == shot_id:
                return index
        raise KeyError(shot_id)

    def _ratings(
        self, beans_id: int, profile: int, grinder_id: int | None, shots: list[Shot]
    ) -> list[Rating]:
        return self._rated([
            s for s in shots
            if (s.beans, s.profile, s.grinder) == (beans_id, profile, grinder_id)
        ])

    def _rated(self, shots: list[Shot]) -> list[Rating]:
        rated = [s for s in shots if s.taste is not None][-MAX_FEEDBACK:]
        return [Rating(s.taste, self.brew(s), s.change) for s in rated]

    # ------------------------------------------------------------------ Was er sagt

    def advice_on(self, shot: Shot) -> Advice:
        """Der Rat zu einem Bezug; ohne Rückmeldung nur, was die Messwerte hergeben."""
        before = self.shots[: self._index(shot.id)]
        history = self._ratings(shot.beans, shot.profile, shot.grinder, before)
        if shot.taste is None:
            return check(self.brew(shot), history)
        return advise(shot.taste, self.brew(shot), shot.strength, history)

    def headline_on(self, shot: Shot, language: str) -> str:
        return phrases.headline(self.advice_on(shot), self.brew(shot), language)

    def text_on(self, shot: Shot, language: str, *, ask: bool = True) -> str:
        advice, brew = self.advice_on(shot), self.brew(shot)
        if shot.taste is None:
            return phrases.unrated(advice, brew, language, ask=ask)
        return phrases.tell(advice, brew, shot.taste, language)

    @property
    def advice(self) -> Advice | None:
        """Der Rat zum letzten Bezug."""
        if self.last_shot is not None:
            return self.advice_on(self.last_shot)
        return self._taste and advise(self._taste, None, self._strength)

    def headline(self, language: str) -> str | None:
        """Was für den nächsten Bezug zählt, in Kurzform für die Anzeige."""
        if (shot := self.repeating) is not None:
            return phrases.repeat_headline(self._recipe(shot), language)
        if self._moved_on:
            before, good = self._before_changing()
            if good is not None:
                return phrases.recipe_headline(self.brew(good), language)
            if before is None:
                known = self.shots_with(self._current, profile=self.profile.id)
                if not known and self.shots_with(self._current):
                    return phrases.say("show.no_shot_profile", language)
                return phrases.say("show.no_shot_on" if known else "show.no_shot_with", language)
            return self.headline_on(before, language)
        if self.last_shot is not None:
            return self.headline_on(self.last_shot, language)
        return self.advice and phrases.headline(self.advice, None, language)

    def text(self, language: str) -> str | None:
        """Was für den nächsten Bezug zählt, in ganzen Sätzen."""
        if (shot := self.repeating) is not None:
            beans = self.combination(shot.beans, shot.profile, language)
            mill = self._said_grinder(shot.grinder, language)
            text = phrases.repeat(self._recipe(shot), shot.name, beans, language, mill)
        elif self._moved_on:
            return self.recall(language)
        elif self.last_shot is not None:
            text = self.text_on(self.last_shot, language)
        else:
            text = None
        if text is not None:
            return self._with_notice(text, language)
        return self.advice and phrases.tell(self.advice, None, self._taste, language)

    def recall(self, language: str) -> str:
        """Was von früher über die Bohnen in der Mühle bekannt ist."""
        before, good = self._before_changing()
        name = self._said_beans(self._current, self.profile.id, self._grinder, language)
        if good is not None:
            mill = self._said_grinder(good.grinder, language)
            beans = self.combination(self._current, self.profile.id, language)
            return self._with_notice(phrases.recipe(self.brew(good), beans, language, mill), language)
        if before is None:
            return phrases.say("no_shot_with", language, beans=name)
        text = self.text_on(before, language, ask=False)
        return self._with_notice(
            phrases.say("last_with", language, beans=name, text=text), language
        )

    def _with_notice(self, text: str, language: str) -> str:
        """Dazu sagen, was am Raum jetzt anders ist als bei dem Bezug, um den es geht."""
        if (basis := self._basis) is None:
            return text
        return " ".join(filter(None, (text, phrases.room_now(self.room.now, basis.room, language))))

    @property
    def _basis(self) -> Shot | None:
        """Auf diesen Bezug stützt sich, was für den nächsten gilt."""
        if (shot := self.repeating) is not None:
            return shot
        if not self._moved_on:
            return self.last_shot
        before, good = self._before_changing()
        return good or before

    def _before_changing(self) -> tuple[Shot | None, Shot | None]:
        """Der letzte Bezug mit Bohnen und Mühle von jetzt und, falls er zählt, der letzte gute.

        Hat der letzte gestört, führt der Rat dazu weiter als das alte Rezept.
        """
        shots = self.shots_with(self._current, self._grinder, self.profile.id)
        last = shots[-1] if shots else None
        if last is None or last.taste not in (None, Taste.GOOD):
            return last, None
        return last, self.good_shot(self._current, self._grinder)

    def answer(self, language: str) -> str:
        """Antwort auf eine Rückmeldung zum letzten Bezug."""
        shot = self.last_shot
        if shot is None:
            return self.text(language)
        other = self._moved_on and phrases.say(
            "other_beans",
            language,
            beans=self._said_beans(shot.beans, shot.profile, shot.grinder, language),
        )
        return " ".join(filter(None, (self._dated(language), other, self.text_on(shot, language))))

    def review(self, language: str) -> str:
        """Antwort auf die Frage nach dem letzten Bezug."""
        if self.last_shot is None:
            return phrases.say("no_shot", language)
        if self._moved_on or self.repeating is not None:
            return self.text(language)
        dated = self._dated(language)
        described = phrases.describe(self.brew(self.last_shot), language, dated=dated is not None)
        return " ".join(filter(None, (dated, described, self.text(language))))

    def _dated(self, language: str) -> str | None:
        """Welcher Bezug gemeint ist, falls es seither schon einen anderen Kaffee gegeben hat."""
        now = dt_util.now()
        if self.last_shot is None or now - self.last_shot.at < RECENT:
            return None
        return phrases.dated(dt_util.as_local(self.last_shot.at), now, language)

    # ------------------------------------------------------------------ Bezüge

    def _selection(self) -> Selection:
        dose = self.profile.dose_g or self._entry.options.get(CONF_DOSE)
        if self.repeating is not None:
            dose = self.repeating.dose_g or dose
        return Selection(
            self._current, self.profile.id, self._grinder, self.grind, dose, self._prepared
        )

    @callback
    def async_begin_shot(self) -> None:
        self.started = self._selection()

    @callback
    def async_add_shot(self, shot: ShotResult, at: datetime) -> None:
        """Neuer Bezug: Der Rat zum vorigen mit diesen Bohnen ist damit abgeschlossen."""
        used = self.started or self._selection()
        self.started = None
        self._conclude(used.beans, used.profile, used.grinder)
        self.shots.append(
            Shot(
                id=self._next_shot,
                beans=used.beans,
                profile=used.profile,
                confirmed=used.prepared is not None,
                at=at,
                metrics=analyse(shot),
                curve=_thinned(shot.curve()),
                grind=used.grind,
                dose_g=used.dose_g,
                grinder=used.grinder,
                room=self.room.now,
            )
        )
        self._next_shot += 1
        if self._prepared is used.prepared:
            self._prepared = self._repeat = None
            if not self._moved_on and self.grind == used.grind:
                self._keep_grind(used.grind)
        self._taste, self._strength = None, Strength.NORMAL
        self._make_room()
        self._async_changed()

    @callback
    def async_rate(
        self,
        taste: Taste | None,
        strength: Strength = Strength.NORMAL,
        shot_id: int | None = None,
    ) -> None:
        """Rückmeldung zu einem Bezug, sonst zum letzten; None nimmt sie zurück."""
        if shot_id is None and self.last_shot is None:
            self._taste, self._strength = taste, strength
        else:
            index = len(self.shots) - 1 if shot_id is None else self._index(shot_id)
            if index == len(self.shots) - 1:
                self._repeat = None  # Jetzt zählt der Rat zu diesem Bezug.
            # Zu einem älteren Bezug kommt der Rat zu spät, der nächste folgte ihm noch nicht.
            self.shots[index] = replace(
                self.shots[index], taste=taste, strength=strength, change=None
            )
        self._async_changed()

    @callback
    def async_move_shot(self, shot_id: int, beans_id: int) -> None:
        """Bezug anderen Bohnen zuordnen, falls er vor dem Umstellen lief."""
        self.async_update_shot(shot_id, beans=beans_id)

    @callback
    def async_assign_shot(self, shot_id: int, beans_id: int, profile_id: int) -> None:
        """Vorschlag bestätigen oder per Direktwahl das passende Rezept übernehmen."""
        shot = self.shot(shot_id)
        profile = self._beans(beans_id).profile(profile_id)
        if (shot.beans, shot.profile) == (beans_id, profile_id):
            if not shot.confirmed:
                self.async_update_shot(shot_id, confirmed=True, remember=True)
            return
        if shot.confirmed:
            raise KeyError(shot_id)  # eine andere Karte hat schon zugeordnet
        grinder = self._last_grinder(beans_id, profile_id) or shot.grinder or self._grinder
        self.async_update_shot(
            shot_id, beans=beans_id, profile=profile_id, grinder=grinder,
            grind=profile.grinds.get(grinder), remember=True,
        )

    @property
    def undoable(self) -> int | None:
        """Nur die unveränderte Direktwahl kann zurückgenommen werden."""
        if self._assignment is None:
            return None
        original, assigned = self._assignment
        try:
            self._beans(original.beans).profile(original.profile)
            if original.grinder is not None:
                self._mill(original.grinder)
            if self.shot(assigned.id) is assigned:
                return assigned.id
        except KeyError:
            pass
        return None

    @callback
    def async_undo_assignment(self, shot_id: int) -> None:
        if self._assignment is None or self.undoable != shot_id:
            raise KeyError(shot_id)
        original, assigned = self._assignment
        self._assignment = None
        if (
            assigned is self.last_shot and not self._moved_on
            and not self.prepared and self.started is None
            and _made_with(original) != _made_with(assigned)
        ):
            self._correct(assigned, original, grind_changed=False)
        self.shots[self._index(shot_id)] = original
        self._async_changed()

    @callback
    def async_update_shot(self, shot_id: int, *, remember: bool = False, **changes: Any) -> None:
        """Bezug speichern, benennen, eine Notiz dazu schreiben oder berichtigen, womit er lief."""
        index = self._index(shot_id)
        before = self.shots[index]
        if "name" in changes:
            changes["name"] = _clean(changes["name"])
        if "note" in changes:
            changes["note"] = (changes["note"] or "").strip()[:MAX_NOTE].strip() or None
        if "grinder" in changes:
            self._mill(changes["grinder"])
        beans = self._beans(changes.get("beans", before.beans))
        if "beans" in changes or "profile" in changes:
            default = beans.selected if beans.id != before.beans else before.profile
            profile = beans.profile(changes.setdefault("profile", default))
            changes["confirmed"] = True
            if (beans.id, profile.id) != (before.beans, before.profile):
                previous = self._beans(before.beans).profile(before.profile)
                if profile.dose_g is not None or previous.dose_g is not None:
                    changes["dose_g"] = profile.dose_g or self._entry.options.get(CONF_DOSE)
        after = replace(before, **changes)
        if _made_with(before)[:3] != _made_with(after)[:3]:
            self._conclude(after.beans, after.profile, after.grinder, before=index)
        if _made_with(after) != _made_with(before):
            after = replace(after, change=None)
            if (
                before is self.last_shot and not self._moved_on
                and not self.prepared and self.started is None
            ):
                self._correct(before, after, grind_changed="grind" in changes)
        self.shots[index] = after
        if remember:
            self._assignment = (before, after)
        self._async_changed()

    def _correct(self, before: Shot, after: Shot, *, grind_changed: bool) -> None:
        """Lief der letzte Bezug mit etwas anderem, ist es das, was jetzt an der Maschine steht."""
        if after.grinder is None:
            return
        adjusted = after.grinder == before.grinder and self.grind != before.grind
        grind = self.grind if adjusted else after.grind
        self._current, self._grinder = after.beans, after.grinder
        self._replace_beans(replace(self.current, selected=after.profile))
        # Die alte Einstellung gehört zur Tasse. Beim bloßen Umhängen darf sie
        # einen bekannten Mahlgrad des Zielprofils nicht verdrängen.
        if self._grinder not in self.profile.grinds or (grind_changed and not adjusted):
            self._keep_grind(grind)

    @callback
    def async_repeat(self, shot_id: int | None) -> None:
        """Bohnen und Mühle so einstellen wie bei einem Bezug und sein Rezept anzeigen."""
        if shot_id is not None:
            shot = self.shot(shot_id)
            self._leave()
            self._current = shot.beans
            self._replace_beans(replace(self.current, selected=shot.profile))
            if shot.grinder is not None:
                self._grinder = shot.grinder
                self._keep_grind(shot.grind)
        self._prepared = object() if shot_id is not None else None
        self._repeat = shot_id
        self._async_changed()

    @callback
    def async_delete_shot(self, shot_id: int) -> None:
        del self.shots[self._index(shot_id)]
        if self._repeat == shot_id:
            self._prepared = self._repeat = None
        self._async_changed()

    def _conclude(
        self, beans_id: int, profile: int, grinder: int | None, before: int | None = None
    ) -> None:
        """Festhalten, was vor dem nächsten vergleichbaren Bezug geraten wurde."""
        shots = self.shots_with(beans_id, grinder, profile)
        if before is not None and shots and self._index(shots[-1].id) >= before:
            return
        if shots and shots[-1].taste is not None:
            shot = shots[-1]
            self.shots[self._index(shot.id)] = replace(
                shot, change=self.advice_on(shot).primary
            )

    def _make_room(self) -> None:
        """Die ältesten Bezüge vergessen. Gespeicherte bleiben und zählen nicht mit.

        Zu allen Bohnen und Mühlen bleiben außerdem der letzte Bezug und die Vorlage.
        """
        if (surplus := sum(not shot.saved for shot in self.shots) - MAX_SHOTS) <= 0:
            return
        keep = {
            shot.id
            for beans_id, profile, grinder in {(s.beans, s.profile, s.grinder) for s in self.shots}
            for shot in (
                *self.shots_with(beans_id, grinder, profile)[-1:],
                self.good_shot(beans_id, grinder, profile),
            )
            if shot is not None
        }
        old = [s.id for s in self.shots if not s.saved and s.id not in keep][:surplus]
        self.shots = [shot for shot in self.shots if shot.id not in old]

    # ------------------------------------------------------------------ Mühle und Bohnen

    @callback
    def async_set_grind(self, value: float) -> None:
        """Neue Einstellung der Mühle. Sie gilt ab dem nächsten Bezug."""
        shot = self.last_shot
        if self.grind is None and shot is not None and not self._moved_on:
            # Erste Angabe überhaupt: Damit wurde wohl schon der letzte Bezug gemahlen.
            self.shots[-1] = replace(shot, grind=value)
        self._keep_grind(value)
        self._async_changed()

    def _keep_grind(self, value: float | None) -> None:
        """So steht die Mühle jetzt, für diese Bohnen und überhaupt."""
        if value is None:
            return
        grinder = self._grinder
        self._replace_grinder(replace(self.grinder, grind=value))
        self._replace_profile(
            self.current, replace(self.profile, grinds={**self.profile.grinds, grinder: value})
        )

    def _leave(self) -> None:
        """Vor einem Wechsel festhalten, wie die Mühle steht."""
        if self.grind is not None:
            self._replace_grinder(replace(self.grinder, grind=self.grind))
        self._repeat = None

    @callback
    def async_new_grinder(
        self,
        name: str | None = None,
        grind_step: float | None = None,
        finer_is_smaller: bool | None = None,
    ) -> Grinder:
        """Weitere Mühle anlegen und benutzen. Heißt schon eine so, ist es die."""
        name = _clean(name)
        if name is not None:
            for grinder in self.grinders:
                if name.casefold() in self._names(grinder):
                    self.async_select_grinder(grinder.id)
                    return self.grinder
        self._leave()
        new = Grinder(
            max(grinder.id for grinder in self.grinders) + 1,
            name,
            grind_step=grind_step,
            finer_is_smaller=finer_is_smaller,
        )
        while any(self._names(new) & self._names(other) for other in self.grinders):
            new = replace(new, id=new.id + 1)  # Jemand hat eine andere „Mühle 2“ genannt.
        self.grinders.append(new)
        self._grinder = new.id
        self._async_changed()
        return new

    @callback
    def async_select_grinder(self, grinder_id: int) -> None:
        """Andere Mühle benutzen. Ihr Mahlgrad für diese Bohnen kommt mit."""
        chosen = self._mill(grinder_id).id
        self._leave()
        self._grinder = chosen
        self._async_changed()

    @callback
    def async_update_grinder(self, grinder_id: int, **changes: Any) -> None:
        """Name, Schrittweite oder Richtung ändern."""
        grinder = self._mill(grinder_id)
        if "name" in changes:
            changes["name"] = _clean(changes["name"])
        changed = replace(grinder, **changes)
        for other in self.grinders:
            if other.id != grinder_id and self._names(other) & self._names(changed):
                raise NameTaken(self.grinder_name(other, "en"))
        self._replace_grinder(changed)
        self._async_changed()

    @callback
    def async_delete_grinder(self, grinder_id: int) -> None:
        """Mühle vergessen. Ihre Bezüge bleiben im Verlauf."""
        self.grinders.remove(self._mill(grinder_id))
        self.shots = [
            replace(shot, grinder=None) if shot.grinder == grinder_id else shot
            for shot in self.shots
        ]
        self.beans = [
            replace(b, profiles=tuple(
                replace(p, grinds={k: v for k, v in p.grinds.items() if k != grinder_id})
                for p in b.profiles
            ))
            for b in self.beans
        ]
        if self.started and self.started.grinder == grinder_id:
            self.started = None
        if not self.grinders:
            self.grinders = [Grinder(1)]
        if self._grinder == grinder_id:
            self._grinder = self.grinders[-1].id
        self._async_changed()

    def _replace_grinder(self, grinder: Grinder) -> None:
        self.grinders = [grinder if old.id == grinder.id else old for old in self.grinders]

    @callback
    def async_set_roast(self, roast: Roast | None) -> None:
        self._replace_beans(replace(self.current, roast=roast))
        self._async_changed()

    @callback
    def async_new_beans(self, name: str | None = None, roast: Roast | None = None) -> Beans:
        """Andere Bohnen in der Mühle: Was für die alten galt, hilft bei ihnen nicht.

        Heißen schon welche so, sind sie wieder da.
        """
        name = _clean(name)
        if name is not None and (known := self._named(name)) is not None:
            self.async_select_beans(known.id)
            return self.current
        self._leave()
        self._prepared = object()
        unused = (
            self.current.name is None and not self.shots_with(self._current)
            and len(self.current.profiles) == 1 and self.profile.name is None
            and not self.started
        )
        if not unused:
            new = Beans(max(beans.id for beans in self.beans) + 1)
            while self._namesake(new) is not None:  # Jemand hat andere „Bohnen 3“ genannt.
                new = Beans(new.id + 1)
            self.beans.append(new)
            self._current = new.id
        self._replace_beans(replace(self.current, name=name, roast=roast or self.current.roast))
        self._taste, self._strength = None, Strength.NORMAL
        self._async_changed()
        return self.current

    @callback
    def async_select_beans(self, beans_id: int, profile: int | None = None) -> None:
        """Bohnen und Profil für genau einen Bezug vorwählen."""
        chosen = self._beans(beans_id)
        selected = chosen.profile(profile)
        self._leave()
        if (self._current, self.profile.id) != (beans_id, selected.id):
            self._current = beans_id
            self._replace_beans(replace(chosen, selected=selected.id))
            self._grinder = self._last_grinder(beans_id, selected.id) or self._grinder
        self._prepared = object()
        self._async_changed()

    def _last_grinder(self, beans_id: int, profile: int) -> int | None:
        return next(
            (
                shot.grinder for shot in reversed(self.shots)
                if shot.beans == beans_id and shot.profile == profile and shot.grinder is not None
            ),
            None,
        )

    def _replace_profile(self, beans: Beans, profile: Profile) -> None:
        profiles = tuple(profile if p.id == profile.id else p for p in beans.profiles)
        self._replace_beans(replace(beans, profiles=profiles))

    @callback
    def async_set_profile(
        self, beans_id: int, name: str, dose_g: float | None, profile: int | None = None
    ) -> None:
        """Profil anlegen und wählen oder bearbeiten. Frühere Siebgewichte bleiben erhalten."""
        beans = self._beans(beans_id)
        name = _clean(name)
        if not name or any(
            p.id != profile and name.casefold() in {p.label("de").casefold(), p.label("en").casefold()}
            for p in beans.profiles
        ):
            raise NameTaken(name or "")
        if profile is not None:
            self._replace_profile(beans, replace(beans.profile(profile), name=name, dose_g=dose_g))
            self._async_changed()
            return
        new = Profile(max(p.id for p in beans.profiles) + 1, name, dose_g)
        self._replace_beans(replace(beans, profiles=(*beans.profiles, new)))
        self.async_select_beans(beans_id, new.id)

    @callback
    def async_delete_profile(self, beans_id: int, profile: int) -> None:
        """Nur unbenutzte Profile entfernen. Auch ein laufender Bezug zählt."""
        beans = self._beans(beans_id)
        beans.profile(profile)
        if (
            len(beans.profiles) <= 1 or self.shots_with(beans_id, profile=profile)
            or (self.started and (self.started.beans, self.started.profile) == (beans_id, profile))
        ):
            raise KeyError(profile)
        profiles = tuple(p for p in beans.profiles if p.id != profile)
        selected = beans.selected
        if selected == profile:
            selected = profiles[0].id
            if beans.id == self._current:
                self._prepared = None
                self._grinder = self._last_grinder(beans_id, selected) or self._grinder
        self._replace_beans(replace(beans, profiles=profiles, selected=selected))
        self._async_changed()

    @callback
    def async_update_beans(self, beans_id: int, **changes: Any) -> None:
        """Name oder Röstung ändern."""
        beans = self._beans(beans_id)
        if "name" in changes:
            changes["name"] = _clean(changes["name"])
            if (known := self._namesake(replace(beans, name=changes["name"]))) is not None:
                raise NameTaken(self.name(known, "en"))
        self._replace_beans(replace(beans, **changes))
        self._async_changed()

    @callback
    def async_delete_beans(self, beans_id: int) -> None:
        """Bohnen mit ihren Bezügen vergessen."""
        self.beans.remove(self._beans(beans_id))
        self.shots = [shot for shot in self.shots if shot.beans != beans_id]
        if not self.beans:
            self.beans = [Beans(1)]
        if self.started and self.started.beans == beans_id:
            self.started = None
        if self._current == beans_id:
            self._prepared = self._repeat = None
            self._current = self.shots[-1].beans if self.shots else self.beans[-1].id
        self._async_changed()

    def _names(self, item: Beans | Grinder) -> set[str]:
        """So heißen die Bohnen oder die Mühle in den beiden Sprachen."""
        name = self.name if isinstance(item, Beans) else self.grinder_name
        return {name(item, language).casefold() for language in ("en", "de")}

    def _named(self, name: str) -> Beans | None:
        """Bohnen, die genau so angezeigt werden."""
        return next((beans for beans in self.beans if name.casefold() in self._names(beans)), None)

    def _namesake(self, beans: Beans) -> Beans | None:
        """Andere Bohnen, die genauso heißen."""
        return next(
            (o for o in self.beans if o.id != beans.id and self._names(o) & self._names(beans)), None
        )

    def _replace_beans(self, beans: Beans) -> None:
        self.beans = [beans if old.id == beans.id else old for old in self.beans]

    # ------------------------------------------------------------------ Listener

    @callback
    def async_add_listener(self, update_callback: Callable[[], None]) -> CALLBACK_TYPE:
        """Wird aufgerufen, wenn sich der Rat oder eine Eingabe geändert haben kann."""
        self._listeners.append(update_callback)
        return lambda: self._listeners.remove(update_callback)

    @callback
    def async_watch_room(self) -> CALLBACK_TYPE:
        """Raumklima beobachten: Ändert es sich merklich, gehört das in den Rat."""
        unsub = self.room.async_add_listener(self._on_room)
        stop = self.room.async_start()

        @callback
        def stop_watching() -> None:
            stop()
            unsub()

        return stop_watching

    @callback
    def _on_room(self) -> None:
        if self._room_notice() != self._notice:
            self.async_update_listeners()

    def _room_notice(self) -> tuple[int, int]:
        return room_shift(self.room.now, self._basis.room) if self._basis else (0, 0)

    @callback
    def async_options_updated(self) -> None:
        self._fill_in_dose()
        self.room.async_refresh()
        self._async_changed()

    def _fill_in_dose(self) -> None:
        """Die erste Angabe zum Siebgewicht gilt auch für frühere Bezüge, und dabei bleibt es."""
        if (dose := self._entry.options.get(CONF_DOSE)) is not None:
            self.shots = [s if s.dose_g is not None else replace(s, dose_g=dose) for s in self.shots]

    @callback
    def async_update_listeners(self) -> None:
        self._notice = self._room_notice()
        for update_callback in list(self._listeners):
            update_callback()

    @callback
    def _async_changed(self) -> None:
        self._store.async_delay_save(self.as_dict, SAVE_DELAY_S)
        self.async_update_listeners()

    # ------------------------------------------------------------------ Speichern

    def as_dict(self) -> dict[str, Any]:
        return {
            "beans": [beans.as_dict() for beans in self.beans],
            "current": self._current,
            "prepared": self.prepared,
            "grinders": [asdict(grinder) for grinder in self.grinders],
            "grinder": self._grinder,
            "repeat": self._repeat,
            "shots": [shot.as_dict() for shot in self.shots],
            "next_shot": self._next_shot,
        }

    async def async_load(self) -> None:
        """Stand von vor dem Neustart laden."""
        data = await self._store.async_load()
        if data is None:
            return
        try:
            beans = [Beans.from_dict(b) for b in data["beans"]]
            shots = [Shot.from_dict(s) for s in data["shots"]]
            current, next_shot = data["current"], data["next_shot"]
            if "grinders" in data:
                grinders = [Grinder(**grinder) for grinder in data["grinders"]]
                grinder, repeat = data["grinder"], data["repeat"]
            else:  # bis 0.3.1 gab es nur eine Mühle
                grinders, grinder, repeat = [Grinder(1, grind=data["grind"])], 1, None
            if not {current, *(shot.beans for shot in shots)} <= {b.id for b in beans}:
                raise ValueError("unbekannte Bohnen")
            profiles = {(b.id, p.id) for b in beans for p in b.profiles}
            if any((s.beans, s.profile) not in profiles for s in shots):
                raise ValueError("unbekanntes Brühprofil")
            used = {grinder, *(shot.grinder for shot in shots if shot.grinder is not None)}
            if not used <= {g.id for g in grinders}:
                raise ValueError("unbekannte Mühle")
        except (KeyError, TypeError, ValueError):
            _LOGGER.warning(
                "Roxy: Gespeicherte Rückmeldungen passen nicht zu dieser Version, "
                "die Vorschläge fangen von vorn an",
                exc_info=True,
            )
            return
        self.beans, self.shots, self.grinders = beans, shots, grinders
        self._current, self._grinder, self._repeat = current, grinder, repeat
        self._prepared = object() if data.get("prepared", repeat is not None) else None
        self._next_shot = next_shot
        self._fill_in_dose()

    async def async_save(self) -> None:
        """Sofort speichern. Beim Neuladen liest der Nachfolger sonst den alten Stand."""
        await self._store.async_save(self.as_dict())

    async def async_remove(self) -> None:
        await self._store.async_remove()


def _made_with(shot: Shot) -> tuple[int, int, int | None, float | None]:
    """Bohnen, Profil, Mühle und Mahlgrad."""
    return shot.beans, shot.profile, shot.grinder, shot.grind


def _clean(name: str | None) -> str | None:
    """Name ohne überflüssige Leerzeichen; None, wenn nichts übrig bleibt."""
    return " ".join((name or "").split())[:MAX_NAME].strip() or None


def _thinned(curve: dict[str, list[float]]) -> dict[str, list[float]]:
    """Lange Kurven ausdünnen, den letzten Punkt aber behalten."""
    count = len(curve["time_s"])
    step = -(-count // CURVE_POINTS)
    if step <= 1:
        return curve
    return {
        key: values[:-1][::step] + values[-1:] for key, values in curve.items()
    }
