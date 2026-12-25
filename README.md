# Roxy Listening App

**Roxy Espresso für Home Assistant**

Eigene Integration, die sich per Bluetooth LE direkt mit der **Roxy Espresso** verbindet und die Live-Bezugsdaten in Home Assistant bereitstellt. Kein Display, keine Zusatz-Hardware außer Bluetooth in Reichweite. Die Integration **liest nur** und schreibt nie etwas an die Maschine.

Protokoll, Parser-Logik und der Testbezug stammen aus [jeurgen/roxy-display](https://github.com/jeurgen/roxy-display) (MIT). Unabhängiges Hobbyprojekt, nicht mit dem Hersteller verbunden.

## Was du bekommst

Entitäts-IDs bei deutscher HA-Sprache (bei Englisch entsprechend `pressure`, `weight` …):

| Entität | Inhalt |
|---|---|
| `sensor.roxy_espresso_druck` | Druck (bar), live alle ~0,4 s während des Bezugs |
| `sensor.roxy_espresso_fluss` | Fluss (mL/s) |
| `sensor.roxy_espresso_gewicht` / `…_zielgewicht` | Gewicht in der Tasse / Zielgewicht (g) |
| `sensor.roxy_espresso_bezugszeit` | laufende Bezugszeit (s) |
| `sensor.roxy_espresso_bruhtemperatur`, `…_heizertemperatur`, `…_zieltemperatur` | Temperaturen (°C), im Leerlauf höchstens alle 15 s |
| `binary_sensor.roxy_espresso_bezug_lauft` | Pumpe läuft |
| `binary_sensor.roxy_espresso_bereit` | Heizer hat Zieltemperatur erreicht (Schwelle einstellbar); bleibt während des Bezugs an |
| `binary_sensor.roxy_espresso_verbunden` | Bluetooth-Verbindung steht (= Maschine an) |
| `sensor.roxy_espresso_letzter_bezug` | Zeitpunkt des letzten Bezugs, Attribute mit Zusammenfassung und Kurve (`curve.time_s/pressure/flow/weight/temp`), bleibt nach Neustart erhalten |
| `sensor.roxy_espresso_letzter_bezug_dauer`, `…_gewicht`, `…_max_druck`, `…_bruhtemperatur` | Ergebnis des letzten Bezugs, bleibt nach Neustart erhalten |
| `sensor.roxy_espresso_bezuge` | Zähler aller Bezüge, die HA mitbekommen hat |
| `event.roxy_espresso_bezug` | Ereignis `shot_finished` nach jedem Bezug, für Automationen |
| `switch.roxy_espresso_fur_roxy_app_freigeben` | trennt HA, damit sich die Roxy-App verbinden kann; geht nach der eingestellten Zeit von selbst aus |

Die Live-Sensoren sind „nicht verfügbar“, solange die Maschine aus ist. Das Ergebnis des letzten Bezugs wird erst ~3 s nach Bezugsende gesetzt, weil die Waage noch nachläuft. Als Nachlauf zählt nur Nachtropfen, nicht das Wegnehmen der Tasse.

Bricht die Verbindung mitten im Bezug ab, läuft er nach dem Neuverbinden weiter. Klappt das nicht innerhalb von 60 s, zählt der Bezug mit den letzten bekannten Werten und dem Attribut `complete: false`.

## Voraussetzungen

- Home Assistant 2025.3 oder neuer mit der **Bluetooth-Integration**.
- Bluetooth in Reichweite der Maschine, das **aktive Verbindungen** kann: ein Bluetooth-Adapter am HA-Rechner oder ein **ESPHome-Bluetooth-Proxy** mit `active: true` in der Küche.
- **Nur eine Verbindung:** Die Roxy nimmt immer nur einen Partner an. Solange HA verbunden ist, kommt die Roxy-App nicht an die Maschine. Dafür gibt es den Freigabe-Schalter.

## Installation

**Über HACS (benutzerdefiniertes Repository):** In HACS → ⋮ → Benutzerdefinierte Repositories `https://github.com/SebasJPS/Roxy-listening-App` als Typ „Integration“ hinzufügen, „Roxy Espresso“ installieren, HA neu starten.

**Von Hand:** Den Ordner `custom_components/roxy` nach `/config/custom_components/roxy` kopieren (z. B. mit dem Samba- oder File-Editor-Add-on) und HA neu starten.

Danach: Maschine einschalten, Roxy-App schließen. HA meldet die Roxy meist von selbst unter *Einstellungen → Geräte & Dienste → Entdeckt*. Sonst *Integration hinzufügen → Roxy Espresso*.

## Einstellungen

*Geräte & Dienste → Roxy Espresso → Konfigurieren*

| Option | Standard | Wirkung |
|---|---|---|
| Freigabedauer für die Roxy-App | 5 min | so lange bleibt HA getrennt, wenn der Schalter eingeschaltet wird |
| Mindestdauer eines Bezugs | 5 s | kürzere Pumpenläufe (Spülen) zählen nicht |
| Bereit-Schwelle | 1,5 °C | „bereit“, sobald der Heizer höchstens so weit unter dem Ziel liegt; geht erst 2 °C tiefer wieder aus |

## Beispiele

**Benachrichtigung nach dem Bezug**

```yaml
alias: Espresso fertig
triggers:
  - trigger: state
    entity_id: event.roxy_espresso_bezug
    not_from: unavailable
actions:
  - action: notify.mobile_app_dein_iphone
    data:
      title: "☕ Bezug fertig"
      message: >-
        {{ trigger.to_state.attributes.duration_s }} s,
        {{ trigger.to_state.attributes.weight_g }} g
        (Ziel {{ trigger.to_state.attributes.target_weight_g }} g),
        max. {{ trigger.to_state.attributes.max_pressure_bar }} bar
```

**Maschine ist aufgeheizt**

```yaml
alias: Roxy bereit
triggers:
  - trigger: state
    entity_id: binary_sensor.roxy_espresso_bereit
    from: "off"
    to: "on"
actions:
  - action: notify.mobile_app_dein_iphone
    data:
      message: "Roxy ist auf Temperatur."
```

**Dashboard: Kurve des letzten Bezugs** (eingebaute Karte, liest aus der Historie)

```yaml
type: history-graph
title: Bezug
hours_to_show: 0.05
entities:
  - entity: sensor.roxy_espresso_druck
  - entity: sensor.roxy_espresso_fluss
  - entity: sensor.roxy_espresso_gewicht
```

## Wenn es hakt

- **Roxy wird nicht gefunden:** Roxy-App schließen (sie hält sonst die Verbindung), Maschine einschalten, Bluetooth-Reichweite prüfen. Ein ESPHome-Proxy direkt neben der Maschine hilft am meisten.
- **Werte fehlen, im Log steht „unvollständige Nachricht“:** Der Bluetooth-Adapter handelt keine größere MTU aus und schneidet die bis zu ~100 Byte langen Nachrichten ab. Mit BlueZ (HA OS) und ESPHome-Proxys passiert das normalerweise nicht.
- **Diagnose:** *Geräte & Dienste → Roxy Espresso → ⋮ → Diagnose herunterladen* enthält die letzten 30 Rohnachrichten. Ausführliche Logs:

```yaml
logger:
  logs:
    custom_components.roxy: debug
```

## Entwicklung

```bash
./scripts/setup-tests   # am besten in einer eigenen venv, Python 3.14
pytest
```

Die Tests spielen einen aufgezeichneten Bezug (`tests/roxy_replay.txt`, 24,9 s / 28,7 g) durch Parser und Integration und prüfen Einrichtung, Live-Werte, Bezugsende, App-Freigabe, Wiederverbinden und Neuladen. GitHub prüft jede Änderung zusätzlich mit der ältesten unterstützten HA-Version, hassfest und HACS.
