# Roxy Listening App

**Roxy Espresso für Home Assistant, mit eingebautem Barista**

Eigene Integration, die sich per Bluetooth LE direkt mit der **Roxy Espresso** verbindet und die Live-Bezugsdaten in Home Assistant bereitstellt. Sagst du danach „Kaffee zu sauer“ oder „Kaffee zu verbrannt“, schlägt der Barista vor, was du am Mahlgrad oder am Profil ändern kannst. Dazu gibt es eine eigene Seite mit Kurve, Bewertung, Bohnen und Verlauf. Kein Display, keine Zusatz-Hardware außer Bluetooth in Reichweite. Die Integration **liest nur** und schreibt nie etwas an die Maschine.

Protokoll, Parser-Logik und der Testbezug stammen aus [jeurgen/roxy-display](https://github.com/jeurgen/roxy-display) (MIT), das Protokoll der Waage von [BOOKOO](https://github.com/BooKooCode/OpenSource) (MIT). Unabhängiges Hobbyprojekt, nicht mit den Herstellern verbunden.

<a href="https://buymeacoffee.com/sebasbe"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="45"></a>

![Letzter Bezug mit Temperatur und Gewicht oben, Druck und Fluss unten sowie Bohnenwahl und Bewertung rechts](docs/barista.png)

## Der Barista

> **Du:** Kaffee zu sauer
>
> **Barista:** Der Mahlgrad passt: 6,4 bar, gut sind 6 bis 9. Mein Vorschlag: das Brühverhältnis von 1 zu 1,7 auf 1 zu 1,9 stellen, also 34 statt 31 Gramm. Etwas mehr Wasser macht ihn milder und holt mehr Süße heraus. […] Hilft das nicht: die Temperatur von 92 auf 94 Grad stellen.

Sprich oder tippe in **Assist**, zum Beispiel in der Home-Assistant-App oder an einem Sprachgerät. Eine Automation brauchst du dafür nicht.

| Du sagst | So schmeckt es |
|---|---|
| „Kaffee zu sauer“ | spitz, wie Zitrone |
| „Kaffee zu bitter“ | wie Tonic oder Grapefruitschale, bleibt hinten auf der Zunge |
| „Kaffee zu verbrannt“ | rauchig, wie Asche oder verbrannter Toast |
| „Kaffee sauer und bitter“ | beides zugleich |
| „Kaffee sauer und dünn“ | spitz und wässrig zugleich |
| „Kaffee zu dünn“ | wässrig, wenig Körper |
| „Kaffee zu stark“ | zu kräftig, sonst aber gut |
| „Kaffee zu trocken“ | pelzig, wie zu lange gezogener Schwarztee |
| „Kaffee salzig“ | salzig, oft bei viel zu schnellem Durchlauf oder durch das Wasser |
| „Kaffee zu fad“ | kräftig genug, aber flach und leblos |
| „Kaffee gut“ | merkt sich den Bezug als Vorlage |

Auch ganze Sätze gehen: „Der Espresso schmeckt immer noch ein bisschen zu sauer“, „Mein Kaffee ist viel zu bitter“. „Ein bisschen“ und „viel zu“ bestimmen, wie groß der nächste Schritt wird. Dazu versteht er „Wie war der letzte Kaffee?“, „Passt der Mahlgrad?“, „Der Kaffee läuft zu schnell durch“ und die Sätze zu den [Bohnen](#bohnen). Englisch versteht er ebenfalls („coffee too sour“).

**Ohne Sprache** geht es genauso: Tippe auf der Seite **Roxy** in der Seitenleiste an, wie der Kaffee war. Der Rat steht direkt daneben, und schon vor der Bewertung siehst du dort, ob der Mahlgrad passt.

**So werden die Vorschläge genauer:**

- **Siebgewicht** (in den Einstellungen): Daraus ergibt sich das Brühverhältnis. Vorgabe sind 18 g. Deine erste Angabe gilt auch für frühere Bezüge, eine spätere Änderung erst ab dem nächsten.
- **Röstung:** Helle Bohnen brauchen heißeres Wasser als dunkle.
- **Mahlgrad:** Trage die Zahl ein, auf der deine Mühle steht. Dann heißt es „11 statt 12“ statt nur „eine Stufe feiner“. Die erste Angabe gilt auch für den letzten Kaffee. Ändere sie danach immer dann, wenn du die Mühle verstellst.
- **Bohnen:** Sag Bescheid, wenn andere in die Mühle kommen. Was bei den alten geholfen hat, gilt für sie nicht.

### Bohnen

Auf der Seite **Roxy** stehen die zuletzt verwendeten Sorten vorn. Für jede Sorte kannst du mehrere **Brühprofile** führen, zum Beispiel Espresso, Café Crème und Ristretto. Sie teilen die Röstung. Mahlgrad, Rückmeldungen und Vorlage merkt sich der Barista je Profil und Mühle.

| Du sagst | Das passiert |
|---|---|
| „Neue Bohnen“ | fängt eine neue Sorte an |
| „Neue Bohnen namens Lavazza Oro“ | ebenso, gleich mit Namen |
| „Die Bohnen heißen Lavazza Oro“ | benennt die Bohnen in der Mühle |
| „Wechsle auf die Bohnen Kenia“, „Ich habe wieder Kenia eingefüllt“ | holt eine bekannte Sorte zurück |
| „Welche Bohnen sind drin?“ | nennt die Sorte in der Mühle |

Auf der Seite „Roxy“ kannst du Sorten umbenennen und löschen. Beim Löschen verschwinden auch ihre Bezüge aus dem Verlauf.

### Brühprofile und Bohnenwechsel

- **Einrichten** – Das Profil **Standard** enthält die bisherigen Bezüge und Mahlgrade einer Sorte. Über den Stift kannst du es z. B. in „Espresso“ umbenennen. Mit **Neues Profil** legst du weitere Zubereitungen an. Beim Siebgewicht gilt die Einstellung der Integration, wenn du das Feld leer lässt. Löschen kannst du ein leeres Profil, solange der Sorte ein weiteres bleibt.
- **Vor dem Bezug** – Wähle unter **Bohnen** die Bohne und das Profil für genau einen Kaffee. Das Häkchen zeigt die Vorauswahl. Ein Spülgang verbraucht sie nicht. Sobald die Pumpe läuft, gilt eine neue Auswahl für die nächste Tasse.
- **Nach dem Bezug** – Ohne Vorauswahl zeichnet Roxy trotzdem auf. Tippe auf **Bestätigen**, wenn der Vorschlag passt, oder direkt auf die richtige Kombination aus Bohne und Profil. Noch nicht bestätigte Bezüge findest du unter **Verlauf → Offen**. Zuordnen und dauerhaft speichern sind unabhängig voneinander.
- **Vertippt?** – Mit **Rückgängig** nimmst du die letzte Zuordnung zurück, solange der Bezug unverändert ist und die Integration nicht neu geladen wurde. Eine Vorauswahl für den nächsten Kaffee bleibt erhalten.

Die Profile sind Namen und Einstellungen für den Barista in Home Assistant. Das Maschinenprofil wählst du weiterhin an der Roxy. Die Integration liest dessen Namen nicht aus.

### Bezüge speichern und wiederholen

Jeder Bezug, den Home Assistant mitliest, landet von selbst im Verlauf. Tippe beim Bezug oder in seiner Verlaufszeile auf den **Stern**, um ihn dauerhaft zu behalten. Über **Name & Notiz** oder bei gespeicherten Bezügen über **Bearbeiten** kannst du ihm einen Namen und eine Notiz geben. Ein offenes Formular bleibt bei der gewählten Tasse, auch wenn schon die nächste läuft. Gespeicherte Bezüge werden nie automatisch gelöscht und haben im Verlauf einen eigenen Filter.

Die Karte zeigt den letzten Bezug der gewählten Bohne und des gewählten Profils. Ist der neueste Bezug noch offen, siehst du ihn zuerst. Einen früheren Bezug öffnest du im Verlauf. Bohnen, Profil, Mühle und Mahlgrad eines Bezugs änderst du mit **Berichtigen**, bei gespeicherten mit **Bearbeiten**.

**Wiederholen** stellt Bohnen, Profil, Mühle und Mahlgrad auf der Seite „Roxy“ wieder so ein wie damals und nennt dir das ganze Rezept: Mahlgrad, Siebgewicht, Temperatur und Menge. An der Mühle und in der Roxy-App stellst du es selbst ein.

Mit den gespeicherten Bezügen der Roxy-App hat das nichts zu tun: Home Assistant kann sie weder lesen noch dort welche ablegen. Bezüge, die du mit verbundener App machst, sieht es nicht.

### Mühlen

Hast du mehrere Mühlen, lege sie auf der Seite „Roxy“ mit **+** an. Jede hat ihre eigene Schrittweite und Richtung und für jedes Brühprofil der Bohnensorte einen eigenen Mahlgrad. Der Barista vergleicht nur Bezüge derselben Mühle. Wechselst du das Profil, kommt die dafür zuletzt verwendete Mühle mit.

### Raumklima

Der Barista berücksichtigt Luftfeuchte und Raumtemperatur, wenn du Sensoren dafür hast. Er nimmt der Reihe nach:

1. die Sensoren, die du unter *Geräte & Dienste → Roxy Espresso → Konfigurieren → Raumklima* auswählst
2. die Sensoren, die in Home Assistant für den Bereich der Roxy festgelegt sind
3. das einzige Gerät in diesem Bereich, das Temperatur und Luftfeuchte misst

Er speichert beide Werte zu jedem Bezug. Ändert sich die Luftfeuchte um mindestens 12 Prozentpunkte oder die Temperatur um mindestens 4 °C, weist er dich vor dem nächsten Bezug darauf hin. Läuft der Kaffee dann bei gleichem Mahlgrad anders durch als beim letzten guten Bezug, nennt er das Raumklima als möglichen Grund.

Seine Zahlen ändert er deswegen nicht: Dass feuchte Luft den Durchlauf bremst, ist eine Faustregel, verlässliche Messwerte dazu gibt es kaum. Was er dir rät, richtet sich weiter nach deinem Bezug.

### Waage von BOOKOO

Hast du eine **Themis Mini** oder **Themis Ultra**, zeigt Home Assistant auch, was die Waage misst: Gewicht, Fluss, Timer und Akku. Das Gewicht der Maschine ist nur berechnet, die Waage misst wirklich.

1. Waage einschalten und die BOOKOO-App schließen.
2. *Geräte & Dienste → Roxy Espresso → Konfigurieren → Waage* öffnen und die Waage auswählen.

Danach verbindet sich Home Assistant von selbst, sobald die Waage an ist. Auf der Seite „Roxy“ steht dann oben ihre Anzeige. Bleiben gültige Messwerte fünf Sekunden lang aus, wird das alte Gewicht ausgeblendet. Spätestens nach zehn Sekunden ohne Messwerte gibt Home Assistant die Verbindung frei und verbindet sich wieder, sobald die Waage ein neues Bluetooth-Signal sendet. Die Maschine zeichnet unabhängig davon weiter auf.

- Die Waage nimmt nur **eine Verbindung** an. Für die BOOKOO-App schaltest du „Für Roxy-App freigeben“ ein, das gibt Maschine und Waage frei.
- Home Assistant **liest nur**. Tarieren und Timer bedienst du an der Waage.
- Der Barista rechnet weiterhin mit dem Gewicht der Maschine.

### Seite und Karte

Nach der Einrichtung steht **Roxy** in der Seitenleiste. Unter **Bezug** siehst du die Livekurven und kannst anschließend den Kaffee bewerten. Unter **Bohnen** verwaltest du Profile, Mühlen und Mahlgrade. Der **Verlauf** zeigt für jede Tasse eine kleine Temperaturkurve und die mittlere Brühtemperatur der Hauptstufe. Tippe auf eine Zeile, um die Kurven zu öffnen oder den Kaffee nachträglich zu bewerten.

Für laufende und frühere Bezüge stehen zwei Ansichten zur Wahl.

- **Geteilt** zeigt oben die gemessene Brühtemperatur in Orange und das Gewicht in Blau, darunter Druck in Petrol und Fluss in Violett. Beide Diagramme teilen sich die Zeitachse. Fahre mit Maus oder Finger über eine Kurve oder nutze die Pfeiltasten, um alle vier Werte zum selben Zeitpunkt abzulesen.
- **Gemeinsam** legt alle vier Kurven übereinander. Tippe auf eine Messgröße oder wähle sie unter **Skala links** aus, um ihre Skala anzuzeigen.

Die gestrichelte orange Linie zeigt die Solltemperatur der jeweiligen Profilstufe, die gepunktete blaue Linie das Zielgewicht. Bei älteren Bezügen ist nur die Solltemperatur der Hauptstufe bekannt. Über **Vorlage** kannst du den letzten guten Bezug mit derselben Bohne, demselben Profil und derselben Mühle einblenden.

Unter **Verbindungen** findest du die Waagendaten und den Schalter **Roxy-App benutzen**. Damit gibt Home Assistant Maschine und Waage für die Apps frei. Solange der Schalter an ist, zeichnet Home Assistant keine Bezüge auf. Schalte ihn wieder aus, damit sich Home Assistant erneut verbindet.

Dasselbe gibt es als Karte für deine eigenen Dashboards: *Karte hinzufügen* und nach „Roxy Barista“ suchen, oder als YAML:

```yaml
type: custom:roxy-barista-card
```

Eine Ressource musst du dafür nicht eintragen. Fehlt die Karte direkt nach der Installation, lade die Seite im Browser neu. In der App hilft es, sie ganz zu schließen und neu zu öffnen.

**Gut zu wissen:**

- Der Barista ist ein **Regelwerk mit Gedächtnis, kein Sprachmodell**. Er vergleicht Druck, Fluss, Temperatur und Brühverhältnis des letzten Bezugs mit Erfahrungswerten für Espresso. Alles läuft in Home Assistant, ohne Internet und ohne Konto.
- Er speichert die letzten 100 Bezüge samt Kurve. Gespeicherte bleiben zusätzlich, ebenso je Sorte, Profil und Mühle der letzte und der letzte gute. In den Rat fließen die letzten 20 Rückmeldungen zu dieser Kombination ein. Hilft ein Weg nicht, schlägt er den nächsten vor, und ein guter Bezug wird zur Vorlage.
- Er **stellt nichts um**. Temperatur und Brühverhältnis änderst du in der Roxy-App (vorher „Für Roxy-App freigeben“ einschalten), den Mahlgrad an der Mühle.
- Er kennt nur die Messwerte und deine Angaben. Wasser und ob das Kaffeemehl gleichmäßig verteilt war, sieht er nicht.
- **Mit Sprachmodell:** Nutzt du in Assist einen KI-Agenten, bekommt er den Barista von selbst als Werkzeug, sobald er Home Assistant steuern darf (nicht bei HA 2026.8 und 2026.9). Die Sätze oben beantwortet weiterhin Home Assistant selbst. Freiere Fragen gehen samt dem Rat an den Anbieter des Sprachmodells.

### Tessera-Bildschirm

Hast du einen Touchscreen mit [Tessera](https://github.com/MaxGramser/homeassistant_espscreen), bringt das Plugin im Ordner [`tessera/`](tessera) deine Roxy darauf. Die Kachel zeigt während des Bezugs Gewicht und Druckkurve, sonst den Rat für den nächsten. Ein Tipp öffnet den ausführlichen Rat, dort bewertest du den Bezug und gibst die Maschine für die Roxy-App frei.

1. In der Tessera-App unter *Plugins* über **Add with a link** hinzufügen: `https://github.com/SebasJPS/Roxy-listening-App/tree/main/tessera`
2. Die Kachel **Roxy Espresso** auf einem Schirm platzieren und mit *Fill from a device* deine Roxy wählen.

Zum Bewerten und Freigeben muss der Schirm Aktionen in Home Assistant ausführen dürfen.

Die Bewertung gilt für den angezeigten Bezug, auch wenn der nächste Espresso schon fertig ist. Wechselt die Anzeige während der Auswahl zum nächsten Bezug, schließt sich die Auswahl. Ein zweiter Tipp auf denselben Geschmack nimmt die Bewertung zurück.

## Was du bekommst

Entitäts-IDs bei deutscher HA-Sprache (bei Englisch entsprechend `pressure`, `weight` …):

| Entität | Inhalt |
|---|---|
| `sensor.roxy_espresso_empfehlung` | Rat des Barista in Kurzform („Mahlgrad passt“, „Temperatur 92 → 90 °C“), ausführlich im Attribut `text` |
| `select.roxy_espresso_geschmack` | wie der letzte Bezug geschmeckt hat |
| `select.roxy_espresso_bohnen`, `text.roxy_espresso_name_der_bohnen`, `button.roxy_espresso_neue_bohnen` | Bohnen in der Mühle: wechseln, benennen, neue anfangen |
| `number.roxy_espresso_mahlgrad`, `select.roxy_espresso_rostung` | Mahlgrad und Röstung der Bohnen in der Mühle |
| `select.roxy_espresso_bruhprofil` | Brühprofil für die ausgewählte Bohnensorte |
| `select.roxy_espresso_muhle` | Mühle, die du gerade benutzt |
| `sensor.roxy_espresso_druck` | Druck (bar), live alle ~0,4 s während des Bezugs |
| `sensor.roxy_espresso_fluss` | Fluss (mL/s) |
| `sensor.roxy_espresso_gewicht` / `…_zielgewicht` | Gewicht in der Tasse / Zielgewicht (g) |
| `sensor.roxy_espresso_bezugszeit` | laufende Bezugszeit (s) |
| `sensor.roxy_espresso_bruhtemperatur`, `…_heizertemperatur`, `…_zieltemperatur` | Temperaturen (°C), im Leerlauf höchstens alle 15 s |
| `binary_sensor.roxy_espresso_bezug_lauft` | Pumpe läuft |
| `binary_sensor.roxy_espresso_bereit` | Heizer hat Zieltemperatur erreicht (Schwelle einstellbar); bleibt während des Bezugs an |
| `binary_sensor.roxy_espresso_verbunden` | Bluetooth-Verbindung steht (= Maschine an) |
| `sensor.roxy_espresso_verbindungsstatus` | warum gerade Werte ankommen oder nicht, mit Tipp, Fehlermeldung, Signalstärke, Adapter und Zahl der Abbrüche in den Attributen |
| `sensor.roxy_espresso_letzter_bezug` | Zeitpunkt des letzten Bezugs, Attribute mit Zusammenfassung und Kurve (`curve.time_s/pressure/flow/weight/temp`), bleibt nach Neustart erhalten |
| `sensor.roxy_espresso_letzter_bezug_dauer`, `…_gewicht`, `…_max_druck`, `…_bruhtemperatur` | Ergebnis des letzten Bezugs, bleibt nach Neustart erhalten |
| `sensor.roxy_espresso_bezuge` | Zähler aller Bezüge, die HA mitbekommen hat |
| `event.roxy_espresso_bezug` | Ereignis `shot_finished` nach jedem Bezug, für Automationen |
| `sensor.roxy_espresso_waage_gewicht`, `…_waage_fluss`, `…_waage_timer`, `…_waage_akku` | Anzeige der Waage (g, g/s, s, %), höchstens zweimal pro Sekunde; nur mit ausgewählter [Waage](#waage-von-bookoo) |
| `binary_sensor.roxy_espresso_waage_verbunden` | Waage ist an und verbunden; klappt das Verbinden nicht, steht der Grund im Attribut `error` |
| `binary_sensor.roxy_espresso_anzeige` | alles für einen [Tessera-Bildschirm](#tessera-bildschirm) in den Attributen (Phase, Werte, Kurve, Rat); an, solange ein Bezug läuft. Der Verlauf speichert die Attribute nicht |
| `switch.roxy_espresso_fur_roxy_app_freigeben` | trennt HA von Maschine und Waage, damit sich die Roxy-App verbinden kann; bleibt an, bis du ihn ausschaltest oder die eingestellte Freigabedauer endet (auch als Schalter auf der Seite „Roxy“) |

**Die IDs gelten, wenn du im Einrichtungsdialog weder Bereich noch eigenen Namen vergibst.** Setze den Bereich danach auf der Geräteseite, dann bleiben sie gleich. Sonst steht er in der ID, z. B. `sensor.kuche_roxy_espresso_druck`. Deine IDs findest du unter *Einstellungen → Geräte & Dienste → Entitäten*.

Die Live-Sensoren sind „nicht verfügbar“, solange die Maschine aus ist. Die Brühtemperatur des letzten Bezugs ist der Mittelwert ab dem ersten Tropfen.

**Das Gewicht** rechnet die Maschine aus ihren Pumpendaten, das ist auf etwa 2 g genau. Das Ergebnis des letzten Bezugs kommt erst ~3 s nach Bezugsende, weil sich dieser Wert noch ändert.

**Als Bezug zählt** ein Pumpenlauf von mindestens 5 s (einstellbar) mit mindestens 1 bar, bei dem mindestens 5 g in der Tasse landen. Kommt bei viel zu feinem Mahlgrad fast nichts heraus, zählt er ab 20 s. Spülen, Heißwasser und Rückspülen zählen nicht, druckloser Filterkaffee deshalb auch nicht.

Bricht die Verbindung mitten im Bezug ab, läuft er nach dem Neuverbinden weiter. Klappt das nicht innerhalb von 60 s, zählt der Bezug mit den letzten bekannten Werten. Fehlen Anfang oder Ende, steht `complete: false` in den Attributen.

## Voraussetzungen

- Home Assistant 2025.3 oder neuer mit der **Bluetooth-Integration**.
- Bluetooth in Reichweite der Maschine, das **aktive Verbindungen** kann: ein Bluetooth-Adapter am HA-Rechner oder ein **ESPHome-Bluetooth-Proxy** mit `active: true` in der Küche.
- **Nur eine Verbindung:** Die Roxy nimmt immer nur einen Partner an. Solange HA verbunden ist, kommt die Roxy-App nicht an die Maschine. Dafür gibt es den Freigabe-Schalter. Nutzt du meistens die App, lass ihn einfach an und schalte ihn nur aus, wenn HA mitlesen soll.

## Installation

[![In Home Assistant öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=SebasJPS&repository=Roxy-listening-App&category=integration)

Schalte zuerst die Maschine ein und schließe die Roxy-App. Der Knopf oben öffnet dieses Repository direkt in deinem Home Assistant.

**Ab Home Assistant 2026.11 (Marketplace):** *Einstellungen → Marketplace → Über Link hinzufügen*. Bestätige den Hinweis, verbinde GitHub, füge `https://github.com/SebasJPS/Roxy-listening-App` mit dem Typ „Integration“ ein, dann *Installieren* und gleich *Einrichten*. Ein Neustart ist nicht nötig.

**Bis Home Assistant 2026.10 (HACS):** HACS → ⋮ → Benutzerdefinierte Repositories, `https://github.com/SebasJPS/Roxy-listening-App` als Typ „Integration“ hinzufügen, „Roxy Espresso“ installieren, HA neu starten.

**Von Hand:** Den Ordner `custom_components/roxy` nach `/config/custom_components/roxy` kopieren (z. B. mit der App, früher Add-on, „Samba share“ oder „File editor“) und HA neu starten.

Nach einem Neustart meldet HA die Roxy meist von selbst unter *Einstellungen → Geräte & Dienste → Entdeckt*. Sonst *Integration hinzufügen → Roxy Espresso*.

## Einstellungen

*Geräte & Dienste → Roxy Espresso → Konfigurieren → Einstellungen*

| Option | Standard | Wirkung |
|---|---|---|
| Freigabedauer für die Roxy-App | 0 min | 0 heißt: Der Freigabe-Schalter bleibt an, bis du ihn ausschaltest. Sonst holt sich HA die Verbindung nach dieser Zeit zurück |
| Mindestdauer eines Bezugs | 5 s | kürzere Pumpenläufe (Spülen) zählen nicht |
| Bereit-Schwelle | 1,5 °C | „bereit“, sobald der Heizer höchstens so weit unter dem Ziel liegt; geht erst 2 °C tiefer wieder aus |
| Siebgewicht | 18 g | so viel Kaffee füllst du ein; daraus ergibt sich das Brühverhältnis |
| Eine Stufe an deiner Mühle | 1 | gilt für Mühlen ohne eigene Angabe: so weit verstellst du die Mühle für einen kleinen Schritt, z. B. 0,25 bei einer stufenlosen Skala |
| Kleinere Zahlen mahlen feiner | an | ausschalten, wenn deine Mühle bei größeren Zahlen feiner mahlt |

## Beispiele

**Benachrichtigung nach dem Bezug, mit der Einschätzung des Barista**

```yaml
alias: Espresso fertig
triggers:
  - trigger: state
    entity_id: event.roxy_espresso_bezug
    not_from: unavailable
    not_to: unavailable
conditions:
  - "{{ trigger.from_state is not none }}"
actions:
  - action: notify.mobile_app_dein_iphone
    data:
      title: "☕ Bezug fertig"
      message: >-
        {{ trigger.to_state.attributes.duration_s }} s,
        {{ trigger.to_state.attributes.weight_g }} g
        (Ziel {{ trigger.to_state.attributes.target_weight_g }} g),
        max. {{ trigger.to_state.attributes.max_pressure_bar }} bar.
        {{ state_attr('sensor.roxy_espresso_empfehlung', 'text') }}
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

Für die Kurve und die Bewertung nimmst du die [Karte](#seite-und-karte). Eigene Diagramme bekommen die Kurve des letzten Bezugs aus dem Attribut `curve` von `sensor.roxy_espresso_letzter_bezug`.

## Wenn es hakt

- **Roxy wird nicht gefunden:** Roxy-App schließen (sie hält sonst die Verbindung), Maschine einschalten, Bluetooth-Reichweite prüfen. Ein ESPHome-Proxy direkt neben der Maschine hilft am meisten.
- **Roxy ist eingerichtet, aber alle Werte sind „nicht verfügbar“:** Gefunden heißt noch nicht verbunden. Den Grund und was hilft zeigt die Seite „Roxy“, ausführlicher der Sensor „Verbindungsstatus“ unter *Diagnose* auf der Geräteseite:

  | Verbindungsstatus | Bedeutung |
  |---|---|
  | Nicht gefunden | HA empfängt die Maschine nicht: aus, zu weit weg oder schon mit einem anderen Gerät verbunden, etwa der Roxy-App |
  | Keine Antwort | Sie ist zu empfangen, antwortet aber nicht: Roxy-App schließen, Maschine aus- und einschalten, sonst einen Proxy näher heranstellen |
  | Abgebrochen | Funkstörung oder zu große Entfernung |
  | Kein freier Bluetooth-Platz | Adapter oder Proxy ist ausgelastet oder erreicht die Maschine nicht |
  | Verbunden, aber keine Werte / Werte nicht abrufbar | Maschine aus- und einschalten, sonst Diagnosedaten herunterladen und den Fehler melden |
  | Fehlgeschlagen | anderer Fehler, siehe Attribut „Fehlermeldung“ |

- **Die Verbindung bricht öfter ab:** Der Sensor „Verbindungsstatus“ zählt im Attribut „Abbrüche in 24 Stunden“ mit. Gezählt wird, was innerhalb einer Minute wieder da ist, seit dem letzten Start der Integration. Ab drei Abbrüchen erscheint auf der Seite „Roxy“ ein Hinweis mit der Signalstärke:
  - **Schwaches Signal (−80 dBm oder weniger, also zum Beispiel −88):** Die Maschine ist zu weit weg. Stelle einen ESPHome-Bluetooth-Proxy in ihre Nähe.
  - **Gutes Signal:** Etwas stört den Funk. Setze einen Bluetooth-Stick an ein USB-Verlängerungskabel, weg von USB-3-Anschlüssen und Festplatten.
  - Wann es passiert ist, wie lange es dauerte und ob gerade ein Bezug lief, steht unter `interruptions` in den Diagnosedaten.
- **Waage wird nicht gefunden oder verbindet sich nicht:** Waage einschalten und die BOOKOO-App schließen, auch auf anderen Handys. Adapter oder Proxy brauchen neben der Maschine einen freien Verbindungsplatz. Woran es zuletzt lag, steht im Attribut „Fehlermeldung“ von „Waage verbunden“.
- **Assist versteht „Kaffee zu sauer“ getippt, aber nicht gesprochen:** Die Spracherkennung „Speech-to-Phrase“ kennt nur feste Sätze. Trage die Sätze dort als eigene Befehle ein oder nimm Whisper oder die Home Assistant Cloud.
- **Der Barista meint einen alten Bezug:** Er kennt nur Bezüge, bei denen HA verbunden war. War die Verbindung für die Roxy-App freigegeben, fehlen sie ihm.
- **Werte fehlen, im Log steht „unvollständige Nachricht“:** Der Bluetooth-Adapter handelt keine größere MTU aus und schneidet die bis zu ~100 Byte langen Nachrichten ab. Mit BlueZ (HA OS) und ESPHome-Proxys passiert das normalerweise nicht.
- **Diagnose:** *Geräte & Dienste → Roxy Espresso → ⋮ → Diagnosedaten herunterladen* enthält den Verbindungsstatus, die letzten 30 Nachrichten, bis zu 1000 Zeilen der letzten Bezüge und die Angaben des Barista (Bohnen, Bezüge, Rückmeldungen). Ausführliche Logs:

```yaml
logger:
  logs:
    custom_components.roxy: debug
```

## Entwicklung

```bash
./scripts/setup-tests   # am besten in einer eigenen venv, Python 3.14
pytest
node --test tests/chart.test.mjs   # Kurvenskalen und Zeitachse der Karte
```

Die Tests spielen einen aufgezeichneten Bezug (`tests/roxy_replay.txt`, 24,9 s / 28,7 g) durch Parser und Integration und prüfen Einrichtung, Live-Werte, Bezugsende, App-Freigabe, Wiederverbinden und Neuladen, dazu die Regeln des Barista, seine Sätze in Assist und die Schnittstelle der Karte. GitHub prüft jede Änderung mit dem neuesten und dem ältesten unterstützten Home Assistant, hassfest und HACS.

So entsteht ein Rat: `protocol.py` liest die Nachrichten, `analysis.py` macht daraus Kennzahlen, `advice.py` wählt nach festen Regeln einen Vorschlag, `phrases.py` formuliert ihn. Diese vier kommen ohne Home Assistant aus. `barista.py` merkt sich Bohnen, Bezüge und Rückmeldungen, `voice.py` versteht die Sätze, `intent.py` und `llm.py` sind der Zugang für Sprachmodelle.

Die Karte liegt als einfaches JavaScript ohne Bibliotheken und ohne Build in `frontend/roxy-barista-card.js`. `dashboard.py` liefert sie aus und legt die Seite in der Seitenleiste an, `websocket.py` versorgt sie mit Daten. `connection.py` ordnet ein, warum eine Verbindung scheitert. `bookoo.py` liest die Nachrichten der Waage, `scale.py` hält ihre Verbindung.

Das Tessera-Plugin in `tessera/` bekommt die Bezugsdaten aus `display.py`. Zum Bewerten ruft es `roxy.rate_shot` für das Auswahlfeld „Geschmack“ auf und übergibt die angezeigte `shot_id` und den Geschmack als `taste`. Mit `python3 tools/preview.py <Pfad>/tessera` aus [tessera-plugins](https://github.com/MaxGramser/tessera-plugins) kannst du das Plugin prüfen und ansehen.

## Unterstützen

Die Integration ist kostenlos. Wenn sie dir zu besserem Espresso verhilft, freue ich mich über einen Kaffee: [buymeacoffee.com/sebasbe](https://buymeacoffee.com/sebasbe).
