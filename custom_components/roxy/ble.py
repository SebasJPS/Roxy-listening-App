"""Gemeinsames der Bluetooth-Verbindungen zu Maschine und Waage."""

from __future__ import annotations

import logging

from bleak_retry_connector import BLEAK_RETRY_EXCEPTIONS, BleakClientWithServiceCache

_LOGGER = logging.getLogger(__name__)

# Im Betrieb übliche Bluetooth-Fehler; alles andere wird als Fehler protokolliert.
CONNECTION_ERRORS = (*BLEAK_RETRY_EXCEPTIONS, OSError)


async def async_disconnect(client: BleakClientWithServiceCache, clear_cache: bool) -> None:
    """Verbindung freigeben, auch wenn sie schon abgebrochen ist.

    Unter Linux beendet erst das die Anmeldung für Nachrichten. Bliebe sie bestehen, käme
    nach dem nächsten Verbinden jede Nachricht einmal mehr an.
    """
    try:
        await client.disconnect()
    except CONNECTION_ERRORS as err:
        _LOGGER.debug("Trennen fehlgeschlagen (%r)", err)
    if clear_cache:
        await client.clear_cache()  # erst jetzt: Es löscht das Gerät in BlueZ.
