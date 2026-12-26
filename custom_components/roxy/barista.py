"""Der Barista: merkt sich Bezüge, Bohnen und Rückmeldungen und gibt dazu den passenden Rat.

Er ist die eine Stelle für alle Wege: Sprache, Auswahlfelder, Sensor und Karte zeigen denselben
Stand. Gespeichert werden nur Messwerte und Eingaben, der Rat wird daraus jedes Mal neu abgeleitet.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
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
    Setup,
    Strength,
    Taste,
    advise,
    check,
    last_good,
)
from .analysis import ShotMetrics, analyse
from .const import CONF_DOSE, CONF_FINER_IS_SMALLER, CONF_GRIND_STEP, DOMAIN
from .protocol import ShotResult

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
SAVE_DELAY_S = 5.0
MAX_SHOTS = 100
MAX_FEEDBACK = 20  # ältere Rückmeldungen sagen über diese Bohnen nichts mehr
CURVE_POINTS = 100
MAX_NAME = 40
SIMILAR = 0.75  # so ähnlich muss ein gesprochener Name dem gespeicherten sein
RECENT = timedelta(minutes=30)  # danach könnte ein anderer Kaffee gemeint sein


class NameTaken(ValueError):
    """Andere Bohnen heißen schon so."""


@dataclass(frozen=True)
class Beans:
    """Bohnen, zwischen denen man wechseln kann."""

    id: int
    name: str | None = None
    roast: Roast | None = None
    grind: float | None = None  # damit wurden sie zuletzt gemahlen

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Beans:
        return cls(**{**data, "roast": data["roast"] and Roast(data["roast"])})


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

    def as_dict(self) -> dict[str, Any]:
        return {
            **vars(self),  # die Kurve bleibt dieselbe Liste, asdict würde sie kopieren
            "at": self.at.isoformat(),
            "metrics": self.metrics.as_dict(),
            "change": self.change and asdict(self.change),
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
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._listeners: list[CALLBACK_TYPE] = []
        self.shots: list[Shot] = []  # der neueste zuletzt
        self.beans: list[Beans] = [Beans(1)]
        self._current = 1  # Bohnen in der Mühle
        self._grind: float | None = None  # so steht die Mühle
        self._next_shot = 1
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
    def grind(self) -> float | None:
        """Aktuelle Einstellung der Mühle."""
        return self._grind if self.current.grind is None else self.current.grind

    @property
    def roast(self) -> Roast | None:
        return self.current.roast

    @property
    def history(self) -> list[Rating]:
        """Frühere Rückmeldungen zu den Bohnen in der Mühle."""
        shots = self.shots if self._changed_beans else self.shots[:-1]
        return self._ratings(self._current, shots)

    @property
    def _changed_beans(self) -> bool:
        """Sind seit dem letzten Bezug andere Bohnen in der Mühle?"""
        return self.last_shot is not None and self.last_shot.beans != self._current

    def name(self, beans: Beans, language: str) -> str:
        return beans.name or phrases.say("beans", language, id=beans.id)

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

    def shots_with(self, beans_id: int) -> list[Shot]:
        return [shot for shot in self.shots if shot.beans == beans_id]

    @property
    def setup(self) -> Setup:
        """Was heute eingestellt ist."""
        options = self._entry.options
        given = {
            key: options[key]
            for key in (CONF_DOSE, CONF_FINER_IS_SMALLER, CONF_GRIND_STEP)
            if key in options
        }
        return Setup(roast=self.roast, **given)

    def brew(self, shot: Shot) -> Brew:
        """Der Bezug, wie ihn die Regeln sehen."""
        setup = replace(self.setup, roast=self._beans(shot.beans).roast)
        if shot.dose_g is not None:
            setup = replace(setup, dose_g=shot.dose_g)
        return Brew(shot.metrics, setup, shot.grind)

    def good_shot(self, beans_id: int) -> Shot | None:
        """Vorlage: der letzte gute Bezug mit diesen Bohnen."""
        good = last_good(self._ratings(beans_id, self.shots))
        return next(
            (s for s in reversed(self.shots_with(beans_id)) if good and self.brew(s) == good), None
        )

    def _beans(self, beans_id: int) -> Beans:
        for beans in self.beans:
            if beans.id == beans_id:
                return beans
        raise KeyError(beans_id)

    def _index(self, shot_id: int) -> int:
        for index, shot in enumerate(self.shots):
            if shot.id == shot_id:
                return index
        raise KeyError(shot_id)

    def _ratings(self, beans_id: int, shots: list[Shot]) -> list[Rating]:
        rated = [s for s in shots if s.beans == beans_id and s.taste is not None]
        return [Rating(s.taste, self.brew(s), s.change) for s in rated[-MAX_FEEDBACK:]]

    # ------------------------------------------------------------------ Was er sagt

    def advice_on(self, shot: Shot) -> Advice:
        """Der Rat zu einem Bezug; ohne Rückmeldung nur, was die Messwerte hergeben."""
        history = self._ratings(shot.beans, self.shots[: self._index(shot.id)])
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
        if self._changed_beans:
            before, good = self._before_changing()
            if good is not None:
                return phrases.recipe_headline(self.brew(good), language)
            if before is None:
                return phrases.say("show.no_shot_with", language)
            return self.headline_on(before, language)
        if self.last_shot is not None:
            return self.headline_on(self.last_shot, language)
        return self.advice and phrases.headline(self.advice, None, language)

    def text(self, language: str) -> str | None:
        """Was für den nächsten Bezug zählt, in ganzen Sätzen."""
        if self._changed_beans:
            return self.recall(language)
        if self.last_shot is not None:
            return self.text_on(self.last_shot, language)
        return self.advice and phrases.tell(self.advice, None, self._taste, language)

    def recall(self, language: str) -> str:
        """Was von früher über die Bohnen in der Mühle bekannt ist."""
        before, good = self._before_changing()
        name = self.name(self.current, language)
        if good is not None:
            return phrases.recipe(self.brew(good), name, language)
        if before is None:
            return phrases.say("no_shot_with", language, beans=name)
        text = self.text_on(before, language, ask=False)
        return phrases.say("last_with", language, beans=name, text=text)

    def _before_changing(self) -> tuple[Shot | None, Shot | None]:
        """Der letzte Bezug mit den Bohnen in der Mühle und, falls er zählt, der letzte gute.

        Hat der letzte gestört, führt der Rat dazu weiter als das alte Rezept.
        """
        shots = self.shots_with(self._current)
        last = shots[-1] if shots else None
        if last is None or last.taste not in (None, Taste.GOOD):
            return last, None
        return last, self.good_shot(self._current)

    def answer(self, language: str) -> str:
        """Antwort auf eine Rückmeldung zum letzten Bezug."""
        shot = self.last_shot
        if shot is None:
            return self.text(language)
        other = self._changed_beans and phrases.say(
            "other_beans", language, beans=self.name(self._beans(shot.beans), language)
        )
        return " ".join(filter(None, (self._dated(language), other, self.text_on(shot, language))))

    def review(self, language: str) -> str:
        """Antwort auf die Frage nach dem letzten Bezug."""
        if self.last_shot is None:
            return phrases.say("no_shot", language)
        if self._changed_beans:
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

    @callback
    def async_add_shot(self, shot: ShotResult, at: datetime) -> None:
        """Neuer Bezug: Der Rat zum vorigen mit diesen Bohnen ist damit abgeschlossen."""
        self._conclude(self._current)
        grind = self.grind
        self.shots.append(
            Shot(
                id=self._next_shot,
                beans=self._current,
                at=at,
                metrics=analyse(shot),
                curve=_thinned(shot.curve()),
                grind=grind,
                dose_g=self._entry.options.get(CONF_DOSE),
            )
        )
        self._next_shot += 1
        self._replace_beans(replace(self.current, grind=grind))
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
            index = -1 if shot_id is None else self._index(shot_id)
            # Zu einem älteren Bezug kommt der Rat zu spät, der nächste folgte ihm noch nicht.
            self.shots[index] = replace(
                self.shots[index], taste=taste, strength=strength, change=None
            )
        self._async_changed()

    @callback
    def async_move_shot(self, shot_id: int, beans_id: int) -> None:
        """Bezug anderen Bohnen zuordnen, falls er vor dem Umstellen lief."""
        index = self._index(shot_id)
        others = self.shots_with(self._beans(beans_id).id)
        if others and self._index(others[-1].id) < index:
            self._conclude(beans_id)
        self.shots[index] = replace(self.shots[index], beans=beans_id, change=None)
        self._async_changed()

    @callback
    def async_delete_shot(self, shot_id: int) -> None:
        del self.shots[self._index(shot_id)]
        self._async_changed()

    def _conclude(self, beans_id: int) -> None:
        """Festhalten, was zum letzten Bezug mit diesen Bohnen geraten wurde."""
        if (shots := self.shots_with(beans_id)) and shots[-1].taste is not None:
            shot = shots[-1]
            self.shots[self._index(shot.id)] = replace(
                shot, change=self.advice_on(shot).primary
            )

    def _make_room(self) -> None:
        """Die ältesten Bezüge vergessen, aber zu allen Bohnen den letzten und die Vorlage behalten."""
        if (surplus := len(self.shots) - MAX_SHOTS) <= 0:
            return
        keep = {
            shot.id
            for beans in self.beans
            for shot in (*self.shots_with(beans.id)[-1:], self.good_shot(beans.id))
            if shot is not None
        }
        old = [shot.id for shot in self.shots if shot.id not in keep][:surplus]
        self.shots = [shot for shot in self.shots if shot.id not in old]

    # ------------------------------------------------------------------ Mühle und Bohnen

    @callback
    def async_set_grind(self, value: float) -> None:
        """Neue Einstellung der Mühle. Sie gilt ab dem nächsten Bezug."""
        shot = self.last_shot
        if self.grind is None and shot is not None and not self._changed_beans:
            # Erste Angabe überhaupt: Damit wurde wohl schon der letzte Bezug gemahlen.
            self.shots[-1] = replace(shot, grind=value)
        self._grind = value
        self._replace_beans(replace(self.current, grind=value))
        self._async_changed()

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
        unused = self.current.name is None and not self.shots_with(self._current)
        if not unused:
            self._grind = self.grind  # Die Mühle steht noch so.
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
    def async_select_beans(self, beans_id: int) -> None:
        """Bohnen in der Mühle wechseln. Ihre Einstellung der Mühle kommt mit."""
        self._grind = self.grind
        self._current = self._beans(beans_id).id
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
        if self._current == beans_id:
            self._current = self.shots[-1].beans if self.shots else self.beans[-1].id
        self._async_changed()

    def _names(self, beans: Beans) -> set[str]:
        """So heißen die Bohnen in den beiden Sprachen."""
        return {self.name(beans, language).casefold() for language in ("en", "de")}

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
    def async_options_updated(self) -> None:
        self._fill_in_dose()
        self._async_changed()

    def _fill_in_dose(self) -> None:
        """Die erste Angabe zum Siebgewicht gilt auch für frühere Bezüge, und dabei bleibt es."""
        if (dose := self._entry.options.get(CONF_DOSE)) is not None:
            self.shots = [s if s.dose_g is not None else replace(s, dose_g=dose) for s in self.shots]

    @callback
    def async_update_listeners(self) -> None:
        for update_callback in list(self._listeners):
            update_callback()

    @callback
    def _async_changed(self) -> None:
        self._store.async_delay_save(self.as_dict, SAVE_DELAY_S)
        self.async_update_listeners()

    # ------------------------------------------------------------------ Speichern

    def as_dict(self) -> dict[str, Any]:
        return {
            "beans": [asdict(beans) for beans in self.beans],
            "current": self._current,
            "grind": self._grind,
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
            current, grind, next_shot = data["current"], data["grind"], data["next_shot"]
            if not {current, *(shot.beans for shot in shots)} <= {b.id for b in beans}:
                raise ValueError("unbekannte Bohnen")
        except (KeyError, TypeError, ValueError):
            _LOGGER.warning(
                "Roxy: Gespeicherte Rückmeldungen passen nicht zu dieser Version, "
                "die Vorschläge fangen von vorn an",
                exc_info=True,
            )
            return
        self.beans, self.shots = beans, shots
        self._current, self._grind, self._next_shot = current, grind, next_shot
        self._fill_in_dose()

    async def async_save(self) -> None:
        """Sofort speichern. Beim Neuladen liest der Nachfolger sonst den alten Stand."""
        await self._store.async_save(self.as_dict())

    async def async_remove(self) -> None:
        await self._store.async_remove()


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
