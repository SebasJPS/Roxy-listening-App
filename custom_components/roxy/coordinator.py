"""Bluetooth-Verbindung zur Roxy: verbinden, Daten abonnieren, neu verbinden, Pause für die App."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable
import dataclasses
from datetime import datetime, timedelta
from enum import IntEnum
import logging
import time

from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import (
    BleakAbortedError,
    BleakClientWithServiceCache,
    establish_connection,
)

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from .barista import Barista
from .ble import CONNECTION_ERRORS, async_close_stale, async_disconnect
from .connection import FAILURES, Connection, Interruption, Status, describe, reason
from .const import (
    ADVERTISEMENT_POLL_S,
    CONF_MIN_SHOT_SECONDS,
    CONF_PAUSE_MINUTES,
    CONF_READY_DELTA,
    CONF_SCALE,
    DEFAULT_MIN_SHOT_SECONDS,
    DEFAULT_PAUSE_MINUTES,
    DEFAULT_READY_DELTA,
    DEVICE_NAME,
    FINALIZE_DELAY_S,
    IDLE_UPDATE_S,
    INTERRUPTED_GRACE_S,
    INTERRUPTION_MAX_S,
    READY_HYSTERESIS_C,
    RECONNECT_FAST_S,
    RECONNECT_MAX_S,
    RECONNECT_MIN_S,
    SEEN_RECENTLY_S,
    SHOT_UUID,
    SILENCE_S,
    SUBSCRIBE_TIMEOUT_S,
    TEMP_UUID,
    WAIT_FOR_ADVERTISEMENT_S,
)
from .protocol import RoxyParser, RoxyState, ShotResult, Update, decode
from .scale import Scale

_LOGGER = logging.getLogger(__name__)

ShotListener = Callable[[ShotResult, datetime], None]


class ShotOrder(IntEnum):
    """Reihenfolge, in der die Entitäten einen neuen Bezug schreiben.

    HA startet Automationen schon beim Schreiben des auslösenden Zustands. Worauf sie
    auslösen, kommt deshalb zuletzt: Dann stimmen alle anderen Werte bereits.
    """

    RESULT = 0
    LAST_SHOT = 1
    EVENT = 2


class RoxyCoordinator:
    """Hält die (einzige) Bluetooth-Verbindung zur Maschine und verteilt die Daten."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, address: str) -> None:
        self.hass = hass
        self.entry = entry
        self.address = address
        self.parser = RoxyParser()
        self.connected = False
        self.connection = Connection(Status.NOT_FOUND)
        self.paused = False
        self.paused_until: datetime | None = None  # None: bis jemand sie beendet
        self.ready: bool | None = None  # Heizer auf Temperatur
        self.last_shot: ShotResult | None = None
        self.last_shot_at: datetime | None = None
        # Rohdaten für die Diagnose: die letzten Nachrichten und die letzten Pumpenläufe
        self.raw_messages: deque[str] = deque(maxlen=30)
        self.raw_shots: deque[str] = deque(maxlen=1000)
        self.interruptions: deque[Interruption] = deque(maxlen=100)  # seit dem Start von HA

        self._listeners: list[CALLBACK_TYPE] = []
        self._shot_listeners: list[tuple[ShotOrder, ShotListener]] = []
        self.barista = Barista(hass, entry)
        self.async_add_shot_listener(self.barista.async_add_shot)  # vor allen Entitäten
        scale = entry.options.get(CONF_SCALE)
        self.scale = Scale(hass, entry, scale) if scale else None
        self._task: asyncio.Task | None = None
        self._stopping = False
        self._advertised = asyncio.Event()
        self._resume = asyncio.Event()
        self._resume.set()
        self._session_end = asyncio.Event()
        self._client: BleakClientWithServiceCache | None = None
        self._connecting: asyncio.Task[BleakClientWithServiceCache] | None = None
        self._last_data = 0.0  # time.monotonic()
        self._session_ended_at = 0.0  # time.monotonic()
        # Abgerissen: wann (auch nach time.monotonic()), und im Bezug?
        self._lost: tuple[datetime, float, bool] | None = None
        self._reached = False  # Kam die letzte Verbindung zustande?
        self._has_values = False  # Kamen in dieser Verbindung schon lesbare Werte?
        self._unreadable: str | None = None  # letzte unlesbare Nachricht dieser Verbindung
        self._heard = True  # Kamen Daten, seit zuletzt eine stille Verbindung erneuert wurde?
        # Beendeter oder abgebrochener Bezug, der noch nicht gewertet ist
        self._pending_shot: ShotResult | None = None
        self._pending_at: datetime | None = None
        self._finalize_unsub: CALLBACK_TYPE | None = None
        self._last_idle_update: float | None = None
        self._resume_unsub: CALLBACK_TYPE | None = None
        self._warned_truncated = False

    # ------------------------------------------------------------------ Optionen

    @property
    def pause_minutes(self) -> int:
        return int(self.entry.options.get(CONF_PAUSE_MINUTES, DEFAULT_PAUSE_MINUTES))

    @property
    def min_shot_seconds(self) -> float:
        return float(self.entry.options.get(CONF_MIN_SHOT_SECONDS, DEFAULT_MIN_SHOT_SECONDS))

    @property
    def ready_delta(self) -> float:
        return float(self.entry.options.get(CONF_READY_DELTA, DEFAULT_READY_DELTA))

    @property
    def state(self) -> RoxyState:
        return self.parser.state

    @property
    def recent_interruptions(self) -> int:
        """Wie oft die Verbindung in den letzten 24 Stunden abgerissen ist."""
        since = dt_util.utcnow() - timedelta(hours=24)
        return sum(item.at > since for item in self.interruptions)

    def connection_text(self, language: str) -> str | None:
        """Was mit der Verbindung los ist und was hilft."""
        return self.connection.text(language, self.recent_interruptions)

    # ------------------------------------------------------------------ Listener

    @callback
    def async_add_listener(self, update_callback: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Wird bei jeder Datenänderung aufgerufen."""
        self._listeners.append(update_callback)
        return lambda: self._listeners.remove(update_callback)

    @callback
    def async_add_shot_listener(
        self, shot_callback: ShotListener, order: ShotOrder = ShotOrder.RESULT
    ) -> CALLBACK_TYPE:
        """Wird einmal pro abgeschlossenem Bezug aufgerufen."""
        listener = (order, shot_callback)
        self._shot_listeners.append(listener)
        self._shot_listeners.sort(key=lambda item: item[0])
        return lambda: self._shot_listeners.remove(listener)

    @callback
    def _async_update_listeners(self) -> None:
        for update_callback in list(self._listeners):
            update_callback()

    @callback
    def async_options_updated(self) -> None:
        """Optionen werden direkt gelesen; "bereit" und der Rat müssen neu bewertet werden."""
        self.ready = None
        self._update_ready()
        self._async_update_listeners()
        self.barista.async_options_updated()

    # ------------------------------------------------------------------ Start/Stopp

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Verbindungsschleife starten. Gibt eine Funktion zum Abmelden des BT-Callbacks zurück."""
        unsub = bluetooth.async_register_callback(
            self.hass,
            self._async_on_advertisement,
            bluetooth.BluetoothCallbackMatcher(address=self.address, connectable=True),
            bluetooth.BluetoothScanningMode.ACTIVE,
        )
        self._task = self.entry.async_create_background_task(
            self.hass, self._async_run(), f"roxy connection {self.address}"
        )
        if self.scale is not None:
            self.scale.async_start()
        return unsub

    async def async_stop(self) -> None:
        """Verbindung trennen und Schleife beenden."""
        self._stopping = True
        self._async_finalize_shot()
        if self._resume_unsub is not None:
            self._resume_unsub()
            self._resume_unsub = None
        if self.scale is not None:
            await self.scale.async_stop()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    @callback
    def _async_on_advertisement(
        self,
        service_info: bluetooth.BluetoothServiceInfoBleak,
        change: bluetooth.BluetoothChange,
    ) -> None:
        self._advertised.set()

    # ------------------------------------------------------------------ Pause für die App

    @callback
    def async_pause(self) -> None:
        """Verbindung freigeben, so lange wie eingestellt."""
        minutes = self.pause_minutes
        self.async_pause_until(dt_util.utcnow() + timedelta(minutes=minutes) if minutes else None)

    @callback
    def async_pause_until(self, until: datetime | None) -> None:
        """Verbindung freigeben, damit sich die offizielle Roxy-App verbinden kann.

        Das gilt auch für die Waage: Sie nimmt ebenfalls nur eine Verbindung an.
        """
        self.paused = True
        self.paused_until = until
        self._lost = None  # gewollt
        self._resume.clear()
        self._session_end.set()
        if self._connecting is not None:
            self._connecting.cancel()
        if self.scale is not None:
            self.scale.async_release()
        if self._resume_unsub is not None:
            self._resume_unsub()
            self._resume_unsub = None
        if until is not None:
            self._resume_unsub = async_call_later(
                self.hass, until - dt_util.utcnow(), self._async_resume_timer
            )
        _LOGGER.info("Roxy: Verbindung freigegeben bis %s", until or "auf Weiteres")
        self.connection = Connection(Status.PAUSED)
        self._async_update_listeners()

    @callback
    def async_resume(self) -> None:
        """Pause beenden und wieder verbinden."""
        if self._resume_unsub is not None:
            self._resume_unsub()
            self._resume_unsub = None
        self.paused = False
        self.paused_until = None
        if self.connection.status is Status.PAUSED:
            self.connection = Connection(Status.CONNECTING)
        self._resume.set()
        self._advertised.set()
        if self.scale is not None:
            self.scale.async_resume()
        self._async_update_listeners()

    @callback
    def _async_resume_timer(self, _now: datetime) -> None:
        self._resume_unsub = None
        self.async_resume()

    # ------------------------------------------------------------------ Verbindungsstatus

    @callback
    def _async_set_status(self, status: Status, error: str | None = None) -> None:
        """Verbindungsstatus ändern, bei Problemen mit dem Empfang in diesem Moment."""
        if self.paused:
            return  # bleibt „freigegeben“, auch wenn die Verbindung noch abgebaut wird
        signal, adapter = self._reception() if status in FAILURES else (None, None)
        connection = Connection(status, error, signal, adapter)
        if connection != self.connection:
            self.connection = connection
            self._async_update_listeners()

    def _reception(self) -> tuple[int | None, str | None]:
        """Wie stark und worüber HA die Maschine zuletzt empfangen hat.

        Verbunden sendet sie nichts, woran HA das messen könnte. Der letzte Wert ist dann der
        von kurz vor dem Verbinden.
        """
        if (info := self._last_service_info()) is None:
            return None, None
        scanner = bluetooth.async_scanner_by_source(self.hass, info.source)
        return info.rssi, describe(scanner.name) if scanner is not None else None

    @callback
    def _async_connected(self) -> None:
        """Verbindung steht. War sie nur kurz weg, zählt das als Abbruch."""
        signal, adapter = self._reception()
        if self._lost is not None:
            at, since, brewing = self._lost
            gap = time.monotonic() - since
            if gap < INTERRUPTION_MAX_S:
                self.interruptions.append(
                    Interruption(at, round(gap, 1), brewing, signal, adapter)
                )
                _LOGGER.info(
                    "Roxy: Verbindung war %.1f s unterbrochen (%s dBm, %s)", gap, signal, adapter
                )
            self._lost = None
        self.connected = True
        self.connection = Connection(Status.CONNECTED, signal=signal, adapter=adapter)
        self._async_update_listeners()

    @callback
    def _async_attempt_failed(self, err: Exception, start: float, backoff: float) -> None:
        """Gescheiterten Versuch einordnen und protokollieren, eine Störung nur einmal."""
        expected = isinstance(err, CONNECTION_ERRORS)
        if self._reached:
            status = Status.REFUSED
        elif expected and not self._seen_before(start):
            # HA kennt eine ausgeschaltete Maschine noch minutenlang. Das ist keine Störung.
            status = Status.NOT_FOUND
        else:
            status = reason(err)
        level = logging.DEBUG
        if not expected:
            level = logging.ERROR
        elif status in FAILURES and self.connection.status not in FAILURES and not self.paused:
            level = logging.WARNING
        _LOGGER.log(
            level,
            "Roxy: keine Verbindung (%s: %r), neuer Versuch in %.0f s",
            status,
            err,
            backoff,
            exc_info=not expected,
        )
        self._async_set_status(status, describe(err))

    # ------------------------------------------------------------------ Verbindungsschleife

    def _ble_device(self) -> BLEDevice | None:
        return bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )

    def _last_service_info(self) -> bluetooth.BluetoothServiceInfoBleak | None:
        return bluetooth.async_last_service_info(self.hass, self.address, connectable=True)

    def _seen_before(self, start: float) -> bool:
        """War die Maschine vor einem Versuch an? Was vor der letzten Trennung war, zählt nicht."""
        return self._advertised_since(max(start - SEEN_RECENTLY_S, self._session_ended_at))

    def _advertised_since(self, start: float) -> bool:
        """Hat sich die Maschine seit `start` (time.monotonic()) zum Verbinden angeboten?"""
        info = self._last_service_info()
        return info is not None and info.time > start

    async def _async_run(self) -> None:
        await async_close_stale(self.address)
        backoff = RECONNECT_MIN_S
        while not self._stopping:
            if self.paused:
                await self._resume.wait()
                continue

            device = self._ble_device()
            if device is None:
                # Maschine aus oder außer Reichweite: auf das nächste Advertisement warten.
                self._async_set_status(Status.NOT_FOUND)
                self._advertised.clear()
                try:
                    async with asyncio.timeout(WAIT_FOR_ADVERTISEMENT_S):
                        await self._advertised.wait()
                except TimeoutError:
                    await async_close_stale(self.address)  # Oder hält Linux sie noch fest?
                continue

            start = time.monotonic()
            if self.connection.status not in FAILURES:  # ein Grund bleibt bis zum Erfolg stehen
                if self._seen_before(start):
                    self._async_set_status(Status.CONNECTING)
                elif self.connection.status is not Status.NOT_FOUND:
                    self._async_set_status(Status.NOT_FOUND)
            try:
                await self._async_session(device)
                backoff = RECONNECT_MIN_S
                if not self.paused and not self._stopping:
                    # Abgerissen oder ausgeschaltet? Sendet sie wieder, geht es gleich weiter.
                    # Kamen keine Werte an, hat Eile keinen Sinn.
                    first = RECONNECT_FAST_S if self._has_values else RECONNECT_MIN_S
                    await self._async_wait_for_retry(
                        RECONNECT_MIN_S, first, self._session_ended_at
                    )
            except Exception as err:  # die Schleife muss jeden Fehler überleben
                self._async_attempt_failed(err, start, backoff)
                await self._async_wait_for_retry(backoff, RECONNECT_MIN_S, time.monotonic())
                backoff = min(backoff * 2, RECONNECT_MAX_S)

    async def _async_wait_for_retry(self, delay: float, first: float, since: float) -> None:
        """Bis zum nächsten Versuch warten, nach `first` nur, bis die Maschine seit `since` sendet."""
        start = time.monotonic()
        await asyncio.sleep(first)
        while time.monotonic() - start < delay and not self._advertised_since(since):
            await asyncio.sleep(ADVERTISEMENT_POLL_S)

    async def _async_session(self, device: BLEDevice) -> None:
        def _on_disconnect(ended: BleakClientWithServiceCache) -> None:
            if self._client in (None, ended):  # nicht die Meldung über eine frühere Verbindung
                self._session_end.set()

        def _on_notify(_sender: object, data: bytearray) -> None:
            if self._client is client:  # Beim Trennen kommen noch Nachzügler.
                self._last_data = time.monotonic()
                self._heard = True
                self._async_handle_message(decode(data))

        self._reached = False
        # Eigene Task, damit „Für Roxy-App freigeben“ auch einen laufenden Versuch abbrechen kann.
        self._connecting = self.hass.async_create_background_task(
            establish_connection(
                BleakClientWithServiceCache,
                device,
                DEVICE_NAME,
                disconnected_callback=_on_disconnect,
                ble_device_callback=lambda: self._ble_device() or device,
            ),
            f"roxy connect {self.address}",
        )
        try:
            client = await self._connecting
        except asyncio.CancelledError:
            if asyncio.current_task().cancelling():
                raise  # die Integration wird entladen
            return
        finally:
            self._connecting = None
        self._client = client
        self._reached = True
        self._has_values = False
        self._unreadable = None
        # Fehlversuche in establish_connection können das Ende schon gemeldet haben.
        self._session_end.clear()
        clear_cache = False
        try:
            if self._stopping or self.paused or not client.is_connected:
                return
            try:
                async with asyncio.timeout(SUBSCRIBE_TIMEOUT_S):
                    await client.start_notify(SHOT_UUID, _on_notify)
                    await client.start_notify(TEMP_UUID, _on_notify)
            except TimeoutError:
                self._reached = False  # keine Antwort, also auch keine Ablehnung
                raise
            except BleakError as err:
                if not client.is_connected:  # der Funk, nicht die Maschine
                    self._reached = False
                    raise BleakAbortedError(str(err)) from err
                clear_cache = True  # vielleicht veraltet, z. B. nach Firmware-Update der Maschine
                raise
            _LOGGER.info("Roxy verbunden (%s)", self.address)
            self._async_connected()
            await self._async_wait_for_session_end()
        finally:
            self._client = None
            self._async_session_ended()
            # Eigene Task: Das Entladen darf das Trennen nicht abbrechen, HA wartet darauf.
            await asyncio.shield(
                self.entry.async_create_task(
                    self.hass, async_disconnect(client, self.address, clear_cache), "roxy disconnect"
                )
            )
            _LOGGER.info("Roxy getrennt")

    async def _async_wait_for_session_end(self) -> None:
        """Warten, bis die Verbindung endet.

        Die Meldung darüber kann verloren gehen (Absturz des Bluetooth-Dienstes, älterer Proxy).
        Dann kommen keine Daten mehr, und die Maschine bietet sich wieder zum Verbinden an.
        Schweigen allein genügt nicht: Vielleicht ist sie nur im Standby.
        """
        self._last_data = time.monotonic()
        while not self._session_end.is_set():
            try:
                async with asyncio.timeout(SILENCE_S):
                    await self._session_end.wait()
            except TimeoutError:
                if not self._has_values:
                    self._async_set_status(Status.NO_DATA, self._unreadable)
                last = self._last_data
                if (
                    self._heard
                    and time.monotonic() - last >= SILENCE_S
                    and self._advertised_since(last)
                ):
                    _LOGGER.info("Roxy: Verbindung unbemerkt abgebrochen, wird erneuert")
                    self._heard = False  # bleibt es still, nicht im Kreis erneuern
                    return

    @callback
    def _async_session_ended(self) -> None:
        """Aufräumen, auch wenn beim Anmelden schon Daten kamen und es dann scheiterte."""
        if self.connected and not self.paused:
            self._lost = dt_util.utcnow(), time.monotonic(), self.state.brewing
        self.connected = False
        self._session_ended_at = time.monotonic()
        if self._pending_shot is not None and self._pending_shot.complete:
            self._async_finalize_shot()  # das Endgewicht kommt nicht mehr
        interrupted = self.parser.reset_live()
        if interrupted is not None and not self._stopping:
            self._async_hold_shot(interrupted, INTERRUPTED_GRACE_S, dt_util.utcnow())
        self._last_idle_update = None
        self._update_ready()
        if not self.paused and self.connection.status not in FAILURES:
            self.connection = Connection(Status.NOT_FOUND)  # meist wurde sie ausgeschaltet
        self._async_update_listeners()

    def _update_ready(self) -> bool:
        """Neu bewerten, ob die Maschine bereit ist. Gibt zurück, ob es sich geändert hat.

        Beim Bezug kühlt der Heizer unter die Schwelle ab; die Maschine bleibt trotzdem bereit.
        """
        st = self.state
        before = self.ready
        if st.temp_heater is None or st.temp_target is None:
            self.ready = None
        else:
            threshold = st.temp_target - self.ready_delta
            if before:
                threshold -= READY_HYSTERESIS_C
            self.ready = st.temp_heater >= threshold or bool(before and st.brewing)
        return self.ready != before

    # ------------------------------------------------------------------ Daten

    @callback
    def _async_handle_message(self, msg: str) -> None:
        """Eine Textnachricht verarbeiten (auch für Tests und Wiedergabe)."""
        self.raw_messages.append(msg)
        if msg.startswith("SHOT:"):
            self.raw_shots.append(msg)
        flags = self.parser.feed(msg)

        if flags & Update.INVALID:
            self._unreadable = msg
            if msg.startswith("SHOT:") and not self._warned_truncated:
                self._warned_truncated = True
                _LOGGER.warning(
                    "Roxy: unvollständige Nachricht (%d Zeichen). Wird die MTU nicht "
                    "ausgehandelt, schneidet der Bluetooth-Adapter Nachrichten ab: %s",
                    len(msg),
                    msg,
                )
            return

        if flags & Update.SHOT_STARTED:
            self._async_finalize_shot()  # falls der vorige noch nicht gewertet ist
            self.barista.async_begin_shot()
        if flags & Update.SHOT_RESUMED:
            self._async_take_pending()  # läuft weiter und wird erst am Ende gewertet
        if flags & Update.SHOT_ENDED and self.parser.last_shot is not None:
            self._async_hold_shot(self.parser.last_shot, FINALIZE_DELAY_S)

        if flags & Update.DATA and not self._has_values:
            self._has_values = True
            if self.connection.status is Status.NO_DATA:
                signal, adapter = self._reception()
                self.connection = Connection(Status.CONNECTED, signal=signal, adapter=adapter)
        ready_changed = self._update_ready()
        throttled = self._throttle_idle(msg)
        if flags & Update.DATA and (ready_changed or not throttled):
            self._async_update_listeners()

    def _throttle_idle(self, msg: str) -> bool:
        """Temperaturen im Leerlauf ausdünnen, Werte während des Bezugs nie."""
        if self.state.brewing or not msg.startswith("TEMP:"):
            return False
        now = time.monotonic()
        if self._last_idle_update is not None and now - self._last_idle_update < IDLE_UPDATE_S:
            return True
        self._last_idle_update = now
        return False

    @callback
    def _async_hold_shot(
        self, shot: ShotResult, delay: float, at: datetime | None = None
    ) -> None:
        """Bezug erst nach `delay` Sekunden werten."""
        self._pending_shot = shot
        self._pending_at = at
        self._finalize_unsub = async_call_later(self.hass, delay, self._async_finalize_timer)

    @callback
    def _async_take_pending(self) -> tuple[ShotResult | None, datetime | None]:
        """Zurückgehaltenen Bezug entnehmen, ohne ihn zu werten."""
        if self._finalize_unsub is not None:
            self._finalize_unsub()
            self._finalize_unsub = None
        shot, at = self._pending_shot, self._pending_at
        self._pending_shot = self._pending_at = None
        return shot, at

    @callback
    def _async_finalize_timer(self, _now: datetime) -> None:
        self._finalize_unsub = None
        self._async_finalize_shot()

    @callback
    def _async_finalize_shot(self) -> None:
        """Zurückgehaltenen Bezug jetzt werten, falls es einen gibt."""
        shot, at = self._async_take_pending()
        if shot is None:
            return
        if shot.duration_s < self.min_shot_seconds:
            self.barista.started = None
            _LOGGER.debug("Roxy: Bezug %.1f s zu kurz, wird nicht gezählt", shot.duration_s)
            return
        if not shot.is_coffee:
            self.barista.started = None
            _LOGGER.debug("Roxy: Spülen oder Heißwasser, wird nicht gezählt: %s", shot.summary())
            return
        self.parser.interrupted = None  # gewertet: Was danach kommt, ist ein neuer Bezug.
        shot = dataclasses.replace(shot, samples=list(shot.samples))  # entkoppeln
        self.last_shot = shot
        self.last_shot_at = at or dt_util.utcnow()
        _LOGGER.debug("Roxy: Bezug fertig %s", shot.summary())
        for _, shot_callback in list(self._shot_listeners):
            shot_callback(shot, self.last_shot_at)
        self._async_update_listeners()
