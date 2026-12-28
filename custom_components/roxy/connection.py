"""Verbindungsstatus: Warum kommen gerade Werte an oder nicht?"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
import re

from bleak_retry_connector import (
    BleakAbortedError,
    BleakNotFoundError,
    BleakOutOfConnectionSlotsError,
)

WEAK_SIGNAL_DBM = -80
# Ab so vielen Abbrüchen in 24 Stunden stimmt etwas nicht. Einzelne sind bei Funk normal.
MANY_INTERRUPTIONS = 3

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
        "weak": "Das Signal ist mit {signal} dBm schwach.",
        "interrupted": (
            "Die Verbindung ist in den letzten 24 Stunden {count}-mal kurz abgebrochen."
        ),
        "move": "Ein Bluetooth-Proxy in der Nähe der Maschine hilft am meisten.",
        "strong": (
            "Das Signal ist mit {signal} dBm stark genug, wahrscheinlich stört also etwas den Funk."
        ),
        "interference": (
            "Steckt ein Bluetooth-Stick am Home-Assistant-Rechner, setze ihn an ein "
            "USB-Verlängerungskabel, weg von USB-3-Anschlüssen und Festplatten. Hilft das nicht, "
            "stelle einen Bluetooth-Proxy in die Nähe der Maschine."
        ),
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
        "weak": "The signal is weak at {signal} dBm.",
        "interrupted": (
            "The connection briefly broke off {count} times in the last 24 hours."
        ),
        "move": "A Bluetooth proxy near the machine helps most.",
        "strong": (
            "The signal is strong enough at {signal} dBm, so something probably interferes with it."
        ),
        "interference": (
            "If a Bluetooth stick is plugged into the Home Assistant computer, put it on a USB "
            "extension cable, away from USB 3 ports and drives. If that does not help, place a "
            "Bluetooth proxy near the machine."
        ),
    },
}


@dataclass(frozen=True)
class Connection:
    """Stand der Verbindung, bei Problemen mit Fehlermeldung und Empfang."""

    status: Status
    error: str | None = None
    signal: int | None = None  # dBm
    adapter: str | None = None

    def text(self, language: str, interruptions: int = 0) -> str | None:
        """Was los ist und was hilft. None, wenn es nichts zu tun gibt.

        `interruptions`: So oft ist die Verbindung in den letzten 24 Stunden abgerissen.
        """
        texts = _TEXTS["de" if language.startswith("de") else "en"]
        weak = self.signal is not None and self.signal <= WEAK_SIGNAL_DBM
        if self.status is Status.CONNECTED and interruptions >= MANY_INTERRUPTIONS:
            if weak:
                parts = ["interrupted", "weak", "move"]
            elif self.signal is not None:
                parts = ["interrupted", "strong", "interference"]
            else:
                parts = ["interrupted", "interference"]
        elif self.status in texts:
            parts = [self.status]
            if weak and self.status in _DEPENDS_ON_SIGNAL:
                parts.append("weak")
        else:
            return None
        signal = f"−{abs(self.signal)}" if self.signal is not None else None
        return " ".join(texts[part].format(count=interruptions, signal=signal) for part in parts)


@dataclass(frozen=True)
class Interruption:
    """Die Verbindung ist abgerissen und kam gleich wieder."""

    at: datetime
    gap_s: float
    brewing: bool
    signal: int | None  # dBm, beim Neuverbinden
    adapter: str | None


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
