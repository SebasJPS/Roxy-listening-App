"""Konstanten der Roxy-Espresso-Integration."""

from __future__ import annotations

DOMAIN = "roxy"
DEVICE_NAME = "ROXY"

SERVICE_UUID = "3f9a5dd1-37be-4822-a1f0-0f4e5d71176d"
SHOT_UUID = "a85d53b6-73ff-464c-bd19-7e3882fc87bd"  # SHOT: alle ~400 ms während des Bezugs
TEMP_UUID = "e0da30a1-7e0d-4a1e-8a08-cd4bb5dc8d83"  # TEMP: alle 1–2 s

CONF_PAUSE_MINUTES = "pause_minutes"
CONF_MIN_SHOT_SECONDS = "min_shot_seconds"
CONF_READY_DELTA = "ready_delta"
# Heißen wie die Felder von advice.Setup, dort stehen auch die Vorgaben.
CONF_DOSE = "dose_g"
CONF_FINER_IS_SMALLER = "finer_is_smaller"
CONF_GRIND_STEP = "grind_step"
CONF_SCALE = "scale"  # Bluetooth-Adresse der Waage
CONF_ROOM_TEMP = "room_temperature"  # Sensoren für das Raumklima
CONF_ROOM_HUMIDITY = "room_humidity"
MAX_GRIND = 1000
DEFAULT_PAUSE_MINUTES = 0  # Freigabe ohne Ende: Die App soll die Maschine behalten
DEFAULT_MIN_SHOT_SECONDS = 5
DEFAULT_READY_DELTA = 1.5  # °C unter Ziel gilt als "bereit"

# Nach dem Bezugsende kommen noch einige Pakete mit dem Endgewicht.
FINALIZE_DELAY_S = 3.0
# Bricht die Verbindung im Bezug ab, kann er so lange nach dem Neuverbinden weiterlaufen.
INTERRUPTED_GRACE_S = 60.0
# "bereit" geht erst wieder aus, wenn der Heizer so weit unter die Schwelle fällt.
READY_HYSTERESIS_C = 2.0
# Temperaturen im Leerlauf höchstens so oft weitergeben (sonst alle 1–2 s ein Datenbankeintrag).
IDLE_UPDATE_S = 15.0
RECONNECT_MIN_S = 5.0
# Nach einem Funkabriss, sobald die Maschine wieder sendet: Im Bezug fehlt sonst ein Stück Kurve.
RECONNECT_FAST_S = 1.0
RECONNECT_MAX_S = 60.0
WAIT_FOR_ADVERTISEMENT_S = 60.0
ADVERTISEMENT_POLL_S = 1.0
# So lange vor einem Versuch muss die Maschine zuletzt gesendet haben, damit sie als „an“ gilt.
SEEN_RECENTLY_S = 60.0
# Antwortet der Bluetooth-Dienst so lange nicht, kommt auch nichts mehr. Funk braucht bis zu 30 s.
SUBSCRIBE_TIMEOUT_S = 35.0
DISCONNECT_TIMEOUT_S = 20.0
# So lange darf die Maschine schweigen, bevor geprüft wird, ob die Verbindung noch besteht.
SILENCE_S = 30.0

# Ist die Maschine so schnell wieder verbunden, war sie nicht aus: Die Verbindung ist abgerissen.
INTERRUPTION_MAX_S = 60.0

# So oft wird nachgesehen, ob die Waage an ist: Sie soll verbunden sein, bis die Tasse steht.
SCALE_POLL_S = 2.0
# Die Waage sendet zehnmal pro Sekunde. Weitergegeben wird höchstens so oft.
SCALE_UPDATE_S = 0.5
# Schweigt sie so lange, gilt ihr letzter Wert nicht mehr.
SCALE_SILENCE_S = 5.0

EVENT_SHOT_FINISHED = "shot_finished"
