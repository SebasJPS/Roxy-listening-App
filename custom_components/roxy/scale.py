"""Bluetooth-Verbindung zur Waage. Sie ist unabhängig von der Maschine und liest nur mit."""

from __future__ import annotations

import asyncio
from collections import deque
import dataclasses
import logging
import time
from typing import Any

from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback

from .ble import CONNECTION_ERRORS, async_close_stale, async_disconnect
from .bookoo import WEIGHT_UUID, Reading, parse
from .connection import describe
from .const import (
    RECONNECT_MAX_S,
    RECONNECT_MIN_S,
    SCALE_POLL_S,
    SCALE_SILENCE_S,
    SCALE_UPDATE_S,
    SEEN_RECENTLY_S,
    SUBSCRIBE_TIMEOUT_S,
)

_LOGGER = logging.getLogger(__name__)


class Scale:
    """Verbindet sich, sobald die Waage an ist, und hält ihre letzten Werte."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, address: str) -> None:
        self.hass = hass
        self.entry = entry
        self.address = address
        self.connected = False
        self.reading: Reading | None = None
        self.error: str | None = None  # woran der letzte Versuch gescheitert ist
        self.raw_messages: deque[str] = deque(maxlen=10)  # für die Diagnose

        self._listeners: list[CALLBACK_TYPE] = []
        self._task: asyncio.Task | None = None
        self._connecting: asyncio.Task[BleakClientWithServiceCache] | None = None
        self._subscribing: asyncio.Task | None = None
        self._client: BleakClientWithServiceCache | None = None
        self._session_end = asyncio.Event()
        self._resume = asyncio.Event()  # nicht gesetzt: freigegeben
        self._resume.set()
        # Zeiten nach time.monotonic()
        self._tried_at = 0.0  # älteste noch interessante Bluetooth-Meldung
        self._last_data = 0.0
        self._updated_at = 0.0

    @callback
    def async_add_listener(self, update_callback: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Wird bei neuen Werten und beim Verbinden und Trennen aufgerufen."""
        self._listeners.append(update_callback)
        return lambda: self._listeners.remove(update_callback)

    @callback
    def _async_update_listeners(self) -> None:
        self._updated_at = time.monotonic()
        for update_callback in list(self._listeners):
            update_callback()

    def as_dict(self) -> dict[str, Any]:
        """Für die Diagnose, ohne Adresse."""
        return {
            "connected": self.connected,
            "error": self.error,
            "reading": self.reading and dataclasses.asdict(self.reading),
            "raw_messages": list(self.raw_messages),
        }

    # ------------------------------------------------------------------ Start, Stopp, Freigabe

    @callback
    def async_start(self) -> None:
        self._task = self.entry.async_create_background_task(
            self.hass, self._async_run(), "roxy scale"
        )

    async def async_stop(self) -> None:
        """Verbindung trennen und Schleife beenden."""
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass

    @callback
    def async_release(self) -> None:
        """Verbindung freigeben, damit eine App die Waage benutzen kann."""
        self._resume.clear()
        self._session_end.set()
        if self._connecting is not None:
            self._connecting.cancel()
        if self._subscribing is not None:
            self._subscribing.cancel()

    @callback
    def async_resume(self) -> None:
        self._resume.set()

    # ------------------------------------------------------------------ Verbindungsschleife

    def _advertised_since(self, start: float) -> bool:
        info = bluetooth.async_last_service_info(self.hass, self.address, connectable=True)
        return info is not None and info.time > start

    def _ble_device(self) -> BLEDevice | None:
        return bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )

    async def _async_run(self) -> None:
        await async_close_stale(self.address)
        backoff = RECONNECT_MIN_S
        retry_at = 0.0
        while True:
            await self._resume.wait()
            # Nur versuchen, wenn die Waage sendet. HA kennt sie nach dem Ausschalten noch
            # minutenlang, und jeder vergebliche Versuch belegt den Adapter, den die Maschine braucht.
            try:
                since = max(time.monotonic() - SEEN_RECENTLY_S, self._tried_at)
                device = self._ble_device() if self._advertised_since(since) else None
                if device is None:
                    # Nach einer Sendepause beim nächsten Einschalten sofort reagieren.
                    backoff, retry_at = RECONNECT_MIN_S, 0.0
                    await asyncio.sleep(SCALE_POLL_S)
                    continue
                if (remaining := retry_at - time.monotonic()) > 0:
                    await asyncio.sleep(min(remaining, SCALE_POLL_S))
                    continue
                # Auch ein einzelnes neues Signal beim Trennen oder in der Wartezeit zählt.
                self._tried_at = time.monotonic()
                await self._async_session(device)
            except Exception as err:  # die Schleife muss jeden Fehler überleben
                expected = isinstance(err, CONNECTION_ERRORS)
                _LOGGER.log(
                    logging.DEBUG if expected else logging.ERROR,
                    "Waage: keine Verbindung (%r), neuer Versuch in %.0f s",
                    err,
                    backoff,
                    exc_info=not expected,
                )
                self.error = describe(err)
                self._async_update_listeners()
                retry_at = time.monotonic() + backoff
                backoff = min(backoff * 2, RECONNECT_MAX_S)
                await asyncio.sleep(RECONNECT_MIN_S)
            else:
                backoff = RECONNECT_MIN_S

    async def _async_session(self, device: BLEDevice) -> None:
        def _on_disconnect(ended: BleakClientWithServiceCache) -> None:
            if self._client is ended:
                self._session_end.set()
                if self._subscribing is not None:
                    self._subscribing.cancel()

        def _on_notify(_sender: object, data: bytearray) -> None:
            if self._client is client and not self._session_end.is_set():
                self._async_handle_message(data)

        # Eigene Task, damit die Freigabe auch einen laufenden Versuch abbrechen kann.
        self._connecting = self.hass.async_create_background_task(
            establish_connection(
                BleakClientWithServiceCache,
                device,
                "BOOKOO",
                disconnected_callback=_on_disconnect,
                ble_device_callback=lambda: self._ble_device() or device,
            ),
            "roxy scale connect",
        )
        try:
            async with asyncio.timeout(SUBSCRIBE_TIMEOUT_S):
                client = await self._connecting
        except asyncio.CancelledError:
            if asyncio.current_task().cancelling():
                raise  # die Integration wird entladen
            return
        finally:
            self._connecting = None
        self._client = client
        # Fehlversuche in establish_connection können das Ende schon gemeldet haben.
        self._session_end.clear()
        clear_cache = False
        try:
            if not self._resume.is_set() or not client.is_connected:
                return
            self._subscribing = self.hass.async_create_background_task(
                client.start_notify(WEIGHT_UUID, _on_notify), "roxy scale subscribe"
            )
            try:
                async with asyncio.timeout(SUBSCRIBE_TIMEOUT_S):
                    await self._subscribing
            except asyncio.CancelledError:
                if asyncio.current_task().cancelling():
                    raise
                return
            except BleakError:
                # Vielleicht veraltet, z. B. nach einem Firmware-Update. Ist die Verbindung weg,
                # lag es am Funk.
                clear_cache = client.is_connected
                raise
            finally:
                self._subscribing = None
            if self._session_end.is_set() or not client.is_connected:
                return
            _LOGGER.info("Waage verbunden")
            if self.reading is None:
                self._last_data = time.monotonic()  # erst ab der Anmeldung Messwerte erwarten
            self.connected = True
            self.error = None
            self._async_update_listeners()
            await self._async_wait_for_session_end()
        finally:
            self._client = None
            self.connected = False
            self.reading = None
            self._async_update_listeners()
            # Eigene Task: Das Entladen darf das Trennen nicht abbrechen, HA wartet darauf.
            await asyncio.shield(
                self.entry.async_create_task(
                    self.hass, async_disconnect(client, self.address, clear_cache), "roxy scale disconnect"
                )
            )
            _LOGGER.info("Waage getrennt")

    async def _async_wait_for_session_end(self) -> None:
        """Warten, bis die Verbindung endet. Die Meldung darüber kann verloren gehen."""
        while not self._session_end.is_set():
            # Nach einer Frist den Wert ausblenden, nach zwei auch ohne neue
            # Bluetooth-Werbung trennen. Eine hängende Verbindung kann sie verhindern.
            deadline = self._last_data + SCALE_SILENCE_S
            if self.reading is None and self.error:
                deadline += SCALE_SILENCE_S
            try:
                async with asyncio.timeout(max(0, deadline - time.monotonic())):
                    await self._session_end.wait()
            except TimeoutError:
                last = self._last_data
                silence = time.monotonic() - last
                if silence < SCALE_SILENCE_S:
                    continue
                if not self.error:
                    self.reading = None
                    self.error = "No valid scale readings"
                    self._async_update_listeners()
                if silence >= 2 * SCALE_SILENCE_S or self._advertised_since(last):
                    return

    @callback
    def _async_handle_message(self, data: bytearray) -> None:
        self.raw_messages.append(data.hex())
        reading = parse(data)
        if reading is None:
            return
        self._last_data = self._tried_at = time.monotonic()
        self.error = None
        first = self.reading is None
        if reading.battery is None and self.reading is not None:
            reading = dataclasses.replace(reading, battery=self.reading.battery)
        self.reading = reading
        if first or self._last_data - self._updated_at >= SCALE_UPDATE_S:
            self._async_update_listeners()
