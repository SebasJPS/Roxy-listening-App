"""Nachrichten der Waagen von BOOKOO, Themis Mini und Themis Ultra (nur lesend).

Reines Python ohne Home-Assistant-Abhängigkeit, damit es sich ohne HA testen lässt.
Aufbau nach https://github.com/BooKooCode/OpenSource (protocols.md beider Waagen, MIT).

20 Byte, etwa zehnmal pro Sekunde:
  [0]     0x03                      [1]      0x0B = Messwerte (0x0D, 0x0F: nur Ultra, ungenutzt)
  [2:5]   Timer (ms)                [5]      Einheit der Anzeige, gesendet wird immer Gramm
  [6]     Vorzeichen + oder -       [7:10]   Gewicht (1/100 g)
  [10]    Vorzeichen + oder -       [11:13]  Fluss (1/100 g/s)
  [13]    Akku (%)                  [14:19]  Abschaltzeit, Ton, Glättung (ungenutzt)
  [19]    Prüfsumme: alle anderen Bytes mit XOR verknüpft
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from functools import reduce
from operator import xor

SERVICE_UUID = "00000ffe-0000-1000-8000-00805f9b34fb"
WEIGHT_UUID = "0000ff11-0000-1000-8000-00805f9b34fb"
ESPRESSO_MONITOR_UUID = "00000fff-0000-1000-8000-00805f9b34fb"

_LENGTH = 20
_HEADER = b"\x03\x0b"


@dataclass(frozen=True)
class Reading:
    """Was die Waage gerade anzeigt."""

    weight: float  # g
    flow: float  # g/s
    timer: float  # s
    battery: int | None  # %, None: nicht gemeldet


def shown(value: float) -> float:
    """Auf 0,1 gerundet wie auf der Waage, ohne „-0,0“."""
    return round(value, 1) + 0.0


def is_scale(name: str | None, service_uuids: Iterable[str]) -> bool:
    """Eine Waage und nicht Drucksensor oder Mühle von BOOKOO?"""
    name = (name or "").upper()
    return name.startswith("BOOKOO") and (
        SERVICE_UUID in service_uuids or name.startswith("BOOKOO_SC")
    )


def parse(data: bytes | bytearray) -> Reading | None:
    """Messwerte lesen. Andere und beschädigte Nachrichten ergeben None."""
    if len(data) != _LENGTH or not data.startswith(_HEADER) or reduce(xor, data) != 0:
        return None
    battery = data[13]
    return Reading(
        weight=_signed(data[6:10]),
        flow=_signed(data[10:13]),
        timer=int.from_bytes(data[2:5], "big") / 1000,
        battery=battery if 1 <= battery <= 100 else None,
    )


def _signed(data: bytes | bytearray) -> float:
    value = int.from_bytes(data[1:], "big") / 100
    return -value if data[:1] == b"-" else value
