"""Verbindungsstatus: Warum kommen gerade Werte an oder nicht?"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import re

from bleak_retry_connector import (
    BleakAbortedError,
    BleakNotFoundError,
    BleakOutOfConnectionSlotsError,
)

WEAK_SIGNAL_DBM = -85

_ADDRESS = re.compile(r"(?:[0-9A-F]{2}[:_-]){5}[0-9A-F]{2}", re.IGNORECASE)


class Status(StrEnum):
    """Zustände des Sensors „Verbindungsstatus“."""

    CONNECTING = "connecting"
    CONNECTED = "connected"
    NO_DATA = "no_data"  # verbunden, aber nichts Lesbares
    PAUSED = "paused"
    NOT_FOUND = "not_found"  # nicht zu empfangen, meist einfach ausgeschaltet
    NO_ANSWER = "no_answer"
    ABORTED = "aborted"
    NO_SLOT = "no_slot"
    REFUSED = "refused"  # verbunden, aber Anmelden für die Werte scheitert
    FAILED = "failed"


# Die Maschine ist zu empfangen, das Verbinden scheitert trotzdem.
FAILURES = frozenset(
    {Status.NO_ANSWER, Status.ABORTED, Status.NO_SLOT, Status.REFUSED, Status.FAILED}
)

_DEPENDS_ON_SIGNAL = {Status.NO_ANSWER, Status.ABORTED, Status.FAILED}

_TEXTS = {
    "de": {
        Status.NO_DATA: (
            "Die Verbindung steht, aber es kommen keine lesbaren Werte an. Schalte die Maschine "
            "aus und wieder ein."
        ),
        Status.NOT_FOUND: (
            "Home Assistant empfängt die Maschine nicht. Sie ist aus, zu weit weg oder schon mit "
            "einem anderen Gerät verbunden. Schalte sie ein und schließe die Roxy-App auf allen "
            "Handys."
        ),
        Status.NO_ANSWER: (
            "Home Assistant empfängt die Maschine, aber sie antwortet nicht auf den "
            "Verbindungsversuch. Schließe die Roxy-App auf allen Handys und schalte die Maschine "
            "aus und wieder ein. Hilft das nicht, ist sie wohl zu weit weg: Ein "
            "Bluetooth-Proxy in ihrer Nähe löst das."
        ),
        Status.ABORTED: (
            "Die Verbindung bricht schon beim Aufbau ab, meist wegen Funkstörungen oder zu großer "
            "Entfernung. Ein Bluetooth-Proxy in der Nähe der Maschine hilft am meisten."
        ),
        Status.NO_SLOT: (
            "Der Bluetooth-Adapter oder Proxy hat keinen freien Verbindungsplatz oder erreicht die "
            "Maschine nicht. Trenne ein anderes Bluetooth-Gerät oder stelle einen weiteren Proxy "
            "in ihre Nähe."
        ),
        Status.REFUSED: (
            "Die Verbindung klappt, aber die Werte lassen sich nicht abrufen. Schalte die Maschine "
            "aus und wieder ein."
        ),
        Status.FAILED: (
            "Die Verbindung ist fehlgeschlagen. Schalte die Maschine aus und wieder ein und starte "
            "Home Assistant neu. Die genaue Fehlermeldung steht beim Sensor „Verbindungsstatus“."
        ),
        "weak": "Das Signal ist mit {signal} dBm sehr schwach.",
    },
    "en": {
        Status.NO_DATA: (
            "The connection is up, but no readable values arrive. Switch the machine off and on "
            "again."
        ),
        Status.NOT_FOUND: (
            "Home Assistant does not receive the machine. It is off, too far away or already "
            "connected to another device. Switch it on and close the Roxy app on all phones."
        ),
        Status.NO_ANSWER: (
            "Home Assistant receives the machine, but it does not answer the connection attempt. "
            "Close the Roxy app on all phones and switch the machine off and on again. If that "
            "does not help, it is probably too far away: a Bluetooth proxy near it solves that."
        ),
        Status.ABORTED: (
            "The connection breaks off while it is being set up, mostly because of interference or "
            "distance. A Bluetooth proxy near the machine helps most."
        ),
        Status.NO_SLOT: (
            "The Bluetooth adapter or proxy has no free connection slot or cannot reach the "
            "machine. Disconnect another Bluetooth device or place another proxy near it."
        ),
        Status.REFUSED: (
            "The connection works, but the values cannot be read. Switch the machine off and on "
            "again."
        ),
        Status.FAILED: (
            "The connection failed. Switch the machine off and on again and restart Home "
            "Assistant. The sensor “Connection status” shows the exact error message."
        ),
        "weak": "The signal is very weak at {signal} dBm.",
    },
}


@dataclass(frozen=True)
class Connection:
    """Stand der Verbindung, bei Problemen mit Fehlermeldung und Empfang."""

    status: Status
    error: str | None = None
    signal: int | None = None  # dBm
    adapter: str | None = None

    def text(self, language: str) -> str | None:
        """Was los ist und was hilft. None, wenn es nichts zu tun gibt."""
        texts = _TEXTS["de" if language.startswith("de") else "en"]
        if (text := texts.get(self.status)) is None:
            return None
        if (
            self.status in _DEPENDS_ON_SIGNAL
            and self.signal is not None
            and self.signal <= WEAK_SIGNAL_DBM
        ):
            text += " " + texts["weak"].format(signal=f"−{-self.signal}")
        return text


def reason(err: Exception) -> Status:
    """Warum ein Verbindungsversuch gescheitert ist."""
    if isinstance(err, BleakOutOfConnectionSlotsError):
        return Status.NO_SLOT
    if isinstance(err, BleakAbortedError):
        return Status.ABORTED
    if isinstance(err, (BleakNotFoundError, TimeoutError)):
        return Status.NO_ANSWER
    return Status.FAILED


def describe(err: Exception) -> str:
    """Fehlermeldung ohne Bluetooth-Adressen, damit man sie weitergeben kann."""
    return _ADDRESS.sub("**", str(err)) or type(err).__name__
