"""Gemeinsames der Bluetooth-Verbindungen zu Maschine und Waage."""

from __future__ import annotations

import asyncio
import logging

from bleak_retry_connector import (
    BLEAK_RETRY_EXCEPTIONS,
    BleakClientWithServiceCache,
    close_stale_connections_by_address,
)

from .const import DISCONNECT_TIMEOUT_S

_LOGGER = logging.getLogger(__name__)

# Im Betrieb übliche Bluetooth-Fehler; alles andere wird als Fehler protokolliert.
CONNECTION_ERRORS = (*BLEAK_RETRY_EXCEPTIONS, OSError)


async def async_close_stale(address: str) -> None:
    """Verbindung beenden, die unter Linux übrig ist, ohne dass sie hier jemand benutzt.

    So etwas bleibt nach einem Absturz von HA oder einem gescheiterten Trennen zurück. Solange
    sie besteht, bietet sich das Gerät nicht zum Verbinden an: HA empfängt es nicht mehr und
    die App auch nicht. Bei einem Proxy räumt ESPHome selbst auf.
    """
    try:
        async with asyncio.timeout(DISCONNECT_TIMEOUT_S):
            await close_stale_connections_by_address(address)
    except CONNECTION_ERRORS as err:
        _LOGGER.debug("Aufräumen fehlgeschlagen (%r)", err)


async def async_disconnect(
    client: BleakClientWithServiceCache, address: str, clear_cache: bool
) -> None:
    """Verbindung freigeben, auch wenn sie schon abgebrochen ist.

    Unter Linux beendet erst das die Anmeldung für Nachrichten. Bliebe sie bestehen, käme
    nach dem nächsten Verbinden jede Nachricht einmal mehr an.
    """
    try:
        async with asyncio.timeout(DISCONNECT_TIMEOUT_S):  # bleak wartet zum Teil endlos
            await client.disconnect()
    except CONNECTION_ERRORS as err:
        _LOGGER.debug("Trennen fehlgeschlagen (%r)", err)
        await async_close_stale(address)
    if clear_cache:
        async with asyncio.timeout(DISCONNECT_TIMEOUT_S):
            await client.clear_cache()  # erst jetzt: Es löscht das Gerät in BlueZ.
