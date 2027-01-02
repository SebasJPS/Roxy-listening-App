/**
 * Barista-Karte der Roxy: Kurve, Bewertung, Rat, Bohnen, Mühlen und Verlauf.
 *
 * Reines JavaScript ohne Bibliotheken und ohne Build. Daten kommen über das Abo „roxy/subscribe“
 * (siehe websocket.py); alle Texte des Barista liefert die Integration fertig formuliert.
 */

const TEXTS = {
  de: {
    off: "Aus oder nicht erreichbar",
    connecting: "Verbindet",
    noConnection: "Keine Verbindung",
    paused: "Für die Roxy-App freigegeben",
    brewing: "Bezug läuft",
    ready: "Bereit",
    heating: "Heizt auf",
    connected: "Verbunden",
    useApp: "Roxy-App benutzen",
    useAppHint: "Eingeschaltet gibt Home Assistant die Verbindung frei.",
    until: (time) => `Home Assistant verbindet sich um ${time} Uhr wieder.`,
    untilOff: "Home Assistant bleibt getrennt, bis du ausschaltest.",
    scale: "Waage",
    battery: "Akku",
    notReady: "Die Roxy ist in Home Assistant gerade nicht bereit.",
    beans: "Bohnen",
    profile: "Brühprofil",
    newProfile: "Neues Profil",
    editProfile: "Profil bearbeiten",
    profilePlaceholder: "z. B. Espresso oder Café Crème",
    profileDose: "Siebgewicht in g",
    prepared: "Vorgewählt",
    prepare: "Bohne oder Profil antippen",
    assign: "Welche Bohnen und welches Profil waren das?",
    confirm: "Bestätigen",
    pending: "Offen",
    thisProfile: "Dieses Profil",
    retryScale: "Keine Messwerte. Roxy versucht, die Waage neu zu verbinden.",
    saving: "Speichert …",
    retrySave: "Speichern fehlgeschlagen. Bitte erneut versuchen.",
    finishEdit: "Bitte zuerst die Bearbeitung abschließen.",
    newBeans: "Neue Bohnen",
    editBeans: "Bohnen bearbeiten",
    name: "Name",
    namePlaceholder: "zum Beispiel Brasil Santos",
    save: "Speichern",
    cancel: "Abbrechen",
    remove: "Löschen",
    removeBeans: (n) =>
      n === 0 ? "Wirklich löschen?" : n === 1 ? "Mit 1 Bezug löschen?" : `Mit ${n} Bezügen löschen?`,
    removeShot: "Bezug löschen",
    really: "Wirklich löschen?",
    grind: "Mahlgrad",
    grindUp: "Mahlgrad erhöhen",
    grindDown: "Mahlgrad verringern",
    shots: (n) => (n === 1 ? "1 Bezug" : `${n} Bezüge`),
    noShot: "Noch kein Bezug. Sobald die Maschine Kaffee macht, erscheint hier die Kurve.",
    noShotWith: (beans) => `Noch kein Bezug mit ${beans}. Der nächste erscheint hier.`,
    lastShot: "Letzter Bezug",
    lastShotWith: "Letzter Bezug mit dieser Auswahl",
    earlierShot: "Früherer Bezug",
    backTo: (beans) => `Zurück zu ${beans}`,
    misplaced: (when, beans) => `Der letzte Bezug (${when}) ist bei ${beans} eingetragen.`,
    belongsTo: (beans) => `War schon mit ${beans}`,
    notRecording: "Solange die Roxy-App benutzt wird, kommen hier keine neuen Bezüge an.",
    incomplete: "Unvollständig, die Verbindung war unterbrochen.",
    time: "Zeit",
    cup: "Tasse",
    ratio: "Verhältnis",
    pressure: "Druck",
    brewTemp: "Brühtemperatur",
    flow: "Fluss",
    dose: "Sieb",
    template: "Vorlage",
    thisShot: "Dieser Bezug",
    lastGood: "Letzter guter",
    good: "gut",
    target: "Ziel",
    chart: "Kurve des Bezugs. Mit den Pfeiltasten Werte ablesen.",
    table: "Messwerte als Tabelle",
    howWasIt: "Wie hat er geschmeckt?",
    howMuch: "Wie sehr stört es?",
    mild: "Etwas",
    normal: "Normal",
    strong: "Sehr",
    barista: "Barista",
    next: "Für den nächsten Bezug",
    onThisShot: "Zu diesem Bezug",
    history: "Verlauf",
    all: "Alle",
    theseBeans: "Diese Bohnen",
    more: "Mehr anzeigen",
    unrated: "Nicht bewertet",
    today: "Heute",
    yesterday: "Gestern",
    beansOfShot: "Bohnen",
    renames: (n) => `Das ändert auch ${n === 1 ? "den bisherigen Bezug" : `die ${n} bisherigen Bezüge`}. Hast du andere Bohnen in der Mühle?`,
    grinder: "Mühle",
    newGrinder: "Neue Mühle",
    editGrinder: "Mühle bearbeiten",
    grinderPlaceholder: "zum Beispiel Niche Zero",
    grindStep: "Eine Stufe an der Mühle",
    direction: "Feiner mahlen",
    finerSmaller: "Kleinere Zahl ist feiner",
    finerLarger: "Größere Zahl ist feiner",
    removeGrinder: (n) => (n === 0 ? "Wirklich löschen?" : "Löschen? Die Bezüge bleiben"),
    saveShot: "Bezug speichern",
    editShot: "Bearbeiten",
    correctShot: "Berichtigen",
    unsaveShot: "Nicht mehr behalten",
    shotName: "Name",
    shotPlaceholder: "zum Beispiel Sonntagsespresso",
    note: "Notiz",
    notePlaceholder: "zum Beispiel Profil in der Roxy-App",
    repeatShot: "Wiederholen",
    stopRepeating: "Nicht wiederholen",
    saved: "Gespeichert",
    room: "Raum",
    roomNow: "Jetzt im Raum",
    humidity: "Luftfeuchte",
    nameTaken: "Diesen Namen gibt es schon.",
    failed: "Das hat nicht geklappt.",
    menu: "Menü öffnen",
  },
  en: {
    off: "Off or out of reach",
    connecting: "Connecting",
    noConnection: "No connection",
    paused: "Released for the Roxy app",
    brewing: "Brewing",
    ready: "Ready",
    heating: "Heating up",
    connected: "Connected",
    useApp: "Use the Roxy app",
    useAppHint: "While on, Home Assistant releases the connection.",
    until: (time) => `Home Assistant reconnects at ${time}.`,
    untilOff: "Home Assistant stays disconnected until you turn this off.",
    scale: "Scale",
    battery: "Battery",
    notReady: "The Roxy is not ready in Home Assistant right now.",
    beans: "Beans",
    profile: "Brew profile",
    newProfile: "New profile",
    editProfile: "Edit profile",
    profilePlaceholder: "e.g. Espresso or Café Crème",
    profileDose: "Dose in g",
    prepared: "Selected",
    prepare: "Tap to select for the next shot",
    assign: "Which beans and profile did you use?",
    confirm: "Confirm",
    pending: "Pending",
    thisProfile: "This profile",
    retryScale: "No readings. Roxy is trying to reconnect the scale.",
    saving: "Saving …",
    retrySave: "Save failed. Please try again.",
    finishEdit: "Please finish editing this shot first.",
    newBeans: "New beans",
    editBeans: "Edit beans",
    name: "Name",
    namePlaceholder: "for example Brasil Santos",
    save: "Save",
    cancel: "Cancel",
    remove: "Delete",
    removeBeans: (n) =>
      n === 0 ? "Really delete?" : n === 1 ? "Delete with 1 shot?" : `Delete with ${n} shots?`,
    removeShot: "Delete shot",
    really: "Really delete?",
    grind: "Grind",
    grindUp: "Increase grind setting",
    grindDown: "Decrease grind setting",
    shots: (n) => (n === 1 ? "1 shot" : `${n} shots`),
    noShot: "No shot yet. The curve appears here as soon as the machine makes coffee.",
    noShotWith: (beans) => `No shot with ${beans} yet. The next one appears here.`,
    lastShot: "Last shot",
    lastShotWith: "Last shot with this selection",
    earlierShot: "Earlier shot",
    backTo: (beans) => `Back to ${beans}`,
    misplaced: (when, beans) => `The last shot (${when}) is filed under ${beans}.`,
    belongsTo: (beans) => `Was already ${beans}`,
    notRecording: "No new shots arrive here while the Roxy app is in use.",
    incomplete: "Incomplete, the connection was interrupted.",
    time: "Time",
    cup: "Cup",
    ratio: "Ratio",
    pressure: "Pressure",
    brewTemp: "Brew temperature",
    flow: "Flow",
    dose: "Dose",
    template: "Reference",
    thisShot: "This shot",
    lastGood: "Last good",
    good: "good",
    target: "Target",
    chart: "Shot curve. Use the arrow keys to read values.",
    table: "Readings as a table",
    howWasIt: "How did it taste?",
    howMuch: "How much does it bother you?",
    mild: "A bit",
    normal: "Normal",
    strong: "A lot",
    barista: "Barista",
    next: "For the next shot",
    onThisShot: "About this shot",
    history: "History",
    all: "All",
    theseBeans: "These beans",
    more: "Show more",
    unrated: "Not rated",
    today: "Today",
    yesterday: "Yesterday",
    beansOfShot: "Beans",
    renames: (n) => `This also changes the ${n === 1 ? "earlier shot" : `${n} earlier shots`}. Are there other beans in the grinder?`,
    grinder: "Grinder",
    newGrinder: "New grinder",
    editGrinder: "Edit grinder",
    grinderPlaceholder: "for example Niche Zero",
    grindStep: "One step on the grinder",
    direction: "Grinding finer",
    finerSmaller: "Smaller number is finer",
    finerLarger: "Larger number is finer",
    removeGrinder: (n) => (n === 0 ? "Really delete?" : "Delete? The shots stay"),
    saveShot: "Save shot",
    editShot: "Edit",
    correctShot: "Correct",
    unsaveShot: "No longer keep",
    shotName: "Name",
    shotPlaceholder: "for example Sunday espresso",
    note: "Note",
    notePlaceholder: "for example the profile in the Roxy app",
    repeatShot: "Repeat",
    stopRepeating: "Do not repeat",
    saved: "Saved",
    room: "Room",
    roomNow: "In the room now",
    humidity: "humidity",
    nameTaken: "This name already exists.",
    failed: "That did not work.",
    menu: "Open menu",
  },
};

const TASTES = [
  "good", "sour", "bitter", "burnt", "watery", "strong",
  "sour_and_bitter", "sour_and_watery", "dry", "salty", "flat",
];
const ROASTS = ["light", "medium", "dark"];
const HISTORY_ROWS = 8;
const RETRY_MS = 5000;
const RECENT_MS = 60 * 60 * 1000; // so lange kann ein Bezug noch bei den falschen Bohnen stehen
const FINISH_MS = 10000; // so lange bleibt die Live-Kurve stehen, bis der Bezug gewertet ist
const SVG = "http://www.w3.org/2000/svg";

const ICONS = {
  cup: "M2,21H20V19H2M20,8H18V5H20M20,3H4V13A4,4 0 0,0 8,17H14A4,4 0 0,0 18,13V10H20A2,2 0 0,0 22,8V5C22,3.89 21.1,3 20,3Z",
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
  minus: "M19,13H5V11H19V13Z",
  edit: "M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.93L14.06,6.18L3,17.25Z",
  scale: "M8.46,15.06L7.05,16.47L5.68,15.1C4.82,16.21 4.24,17.54 4.06,19H6V21H2V20C2,15.16 5.44,11.13 10,10.2V8.2L2,5V3H22V5L14,8.2V10.2C18.56,11.13 22,15.16 22,20V21H18V19H19.94C19.76,17.54 19.18,16.21 18.32,15.1L16.95,16.47L15.54,15.06L16.91,13.68C15.8,12.82 14.46,12.24 13,12.06V14H11V12.06C9.54,12.24 8.2,12.82 7.09,13.68L8.46,15.06M12,18A2,2 0 0,1 14,20A2,2 0 0,1 12,22C11.68,22 11.38,21.93 11.12,21.79L7.27,20L11.12,18.21C11.38,18.07 11.68,18 12,18Z",
  star: "M12,17.27L18.18,21L16.54,13.97L22,9.24L14.81,8.62L12,2L9.19,8.62L2,9.24L7.45,13.97L5.82,21L12,17.27Z",
  info: "M13,9H11V7H13M13,17H11V11H13M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2Z",
};

/** DOM-Element bauen. Text landet immer als Textknoten, nie als HTML. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "value") node.value = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(2).filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

function svg(tag, attributes = {}, text) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

function icon(name) {
  const node = svg("svg", { viewBox: "0 0 24 24", "aria-hidden": "true", class: "icon" });
  node.append(svg("path", { d: ICONS[name] }));
  return node;
}

/** Obergrenze der Achse und glatte Teilstriche. */
function scaleFor(max, candidates) {
  const [top, step] = candidates.find(([limit]) => max <= limit) ?? [];
  if (top !== undefined) return { top, step };
  const wide = Math.ceil(max / 50) * 50;
  return { top: wide, step: wide / 2 };
}

/** Auch der Anstieg um wenige Grad soll auf der Temperaturskala erkennbar sein. */
function temperatureScale(curve, reference) {
  const values = [...curve.temp, ...curve.temp_target, ...(reference?.temp ?? [])];
  const low = Math.min(...values) - 0.5;
  const high = Math.max(...values) + 0.5;
  const step = [1, 2, 5, 10, 20, 50].find((s) => (high - low) / s <= 4) ?? Math.ceil((high - low) / 4);
  const bottom = Math.floor(low / step) * step;
  return { bottom, top: Math.max(bottom + 2 * step, Math.ceil(high / step) * step), step };
}

/** Index des Messpunkts, der dem Zeitpunkt am nächsten liegt. */
function nearest(times, t) {
  let best = 0;
  for (let i = 1; i < times.length; i++) {
    if (Math.abs(times[i] - t) < Math.abs(times[best] - t)) best = i;
  }
  return best;
}

class RoxyBaristaCard extends HTMLElement {
  constructor() {
    super();
    this._config = {};
    this._selected = null; // null: der letzte Bezug mit den Bohnen in der Mühle
    this._details = new Map(); // Kurve und Rat je Bezug
    this._live = null;
    this._draft = null; // Bohnen, die gerade angelegt oder bearbeitet werden
    this._profileDraft = null;
    this._millDraft = null; // Mühle, die gerade angelegt oder bearbeitet wird
    this._shotDraft = null; // Angaben zu einem Bezug beim Speichern oder Berichtigen
    this._outdated = false; // seit dem Bearbeiten gibt es einen neuen Bezug oder andere Bohnen
    this._confirming = null; // was ein zweiter Klick löscht
    this._filter = "all";
    this._rows = HISTORY_ROWS;
    this._grind = null; // eingestellt, aber von der Integration noch nicht bestätigt
    this._grinding = 0;
    this._width = 0;
    this._pressed = false; // ein Knopf ist gerade gedrückt
    this._waiting = false;
    this._onReady = () => this._reconnect();
    this._onRelease = () => {
      // Der Klick kommt erst nach dem Loslassen.
      if (this._pressed) this._releasing = setTimeout(() => this._release());
    };
  }

  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    const changed = this._config.entry_id !== config.entry_id;
    this._config = config;
    if (changed && this._hass) this._reconnect();
  }

  getCardSize() {
    return 14;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  set hass(hass) {
    const before = this._hass;
    this._hass = hass;
    this.toggleAttribute("dark", Boolean(hass.themes?.darkMode));
    const language = hass.locale?.language ?? hass.language ?? "en";
    if (language !== this._language) {
      this._language = language;
      this._t = TEXTS[language.split("-")[0]] ?? TEXTS.en;
      this._reconnect();
    } else if (before?.connection !== hass.connection) {
      this._reconnect();
    }
  }

  connectedCallback() {
    if (!this.shadowRoot) this._build();
    this._resize = new ResizeObserver(([entry]) => {
      const width = Math.round(entry.contentRect.width);
      if (width && width !== this._width) {
        this._width = width;
        this._renderShot();
      }
    });
    this._resize.observe(this._sections.shot);
    window.addEventListener("pointerup", this._onRelease, true);
    window.addEventListener("pointercancel", this._onRelease, true);
    if (this._hass) this._reconnect();
  }

  disconnectedCallback() {
    this._resize?.disconnect();
    window.removeEventListener("pointerup", this._onRelease, true);
    window.removeEventListener("pointercancel", this._onRelease, true);
    this._pressed = false;
    this._close();
  }

  // ------------------------------------------------------------------ Verbindung

  _reconnect() {
    this._close();
    if (this.isConnected) this._open();
  }

  _close() {
    this._session = null;
    clearTimeout(this._retry);
    clearTimeout(this._finish);
    this._connection?.removeEventListener("ready", this._onReady);
    this._connection = null;
    this._unsubscribe?.();
    this._unsubscribe = null;
    this._live = null;
  }

  async _open() {
    const session = (this._session = {});
    const connection = (this._connection = this._hass.connection);
    // Nach einem Neustart von HA selbst neu anmelden: Die Integration lädt oft erst später.
    connection.addEventListener("ready", this._onReady);
    try {
      const unsubscribe = await connection.subscribeMessage(
        (event) => session === this._session && this._receive(event),
        {
          type: "roxy/subscribe",
          language: this._language,
          ...(this._config.entry_id ? { entry_id: this._config.entry_id } : {}),
        },
        { resubscribe: false },
      );
      const leave = () => Promise.resolve(unsubscribe()).catch(() => {}); // vielleicht schon weg
      if (session === this._session) this._unsubscribe = leave;
      else leave();
    } catch {
      if (session !== this._session) return;
      this._receive({ type: "not_ready" });
      this._retry = setTimeout(() => this._reconnect(), RETRY_MS);
    }
  }

  _receive(event) {
    if (event.type === "not_ready") {
      this._barista = this._machine = this._live = this._scale = this._room = null;
      this._render();
    } else if (event.type === "machine") {
      const { brewing, paused } = this._machine ?? {};
      this._machine = event;
      if (paused !== event.paused) this._renderSoon();
      if (brewing && !event.brewing) {
        this._finish = setTimeout(() => {
          this._live = null; // gespült, zählt nicht als Bezug
          this._render();
        }, FINISH_MS);
      }
      this._renderHeader();
      this._renderApp();
    } else if (event.type === "scale") {
      this._scale = event;
      this._renderScale();
    } else if (event.type === "room") {
      this._room = event;
      if (this._pressed) this._waiting = true;
      else this._renderAdvice(); // Alles neu zu bauen, schlösse eine offene Auswahl.
    } else if (event.type === "live") {
      this._takeLive(event);
    } else if (event.type === "barista") {
      this._takeBarista(event);
    }
  }

  _takeLive(event) {
    if (event.reset || !this._live) {
      clearTimeout(this._finish);
      this._follow();
      this._live = {
        beans: event.beans, profile: event.profile, grinder: event.grinder,
        curve: { time_s: [], pressure: [], flow: [], weight: [], temp: [], temp_target: [] },
      };
    }
    this._live.target = event.target;
    for (const [key, values] of Object.entries(event.curve)) this._live.curve[key].push(...values);
    if (event.reset) this._renderSoon();
    else if (!this._shotDraft) this._renderShot();
  }

  _takeBarista(event) {
    const newest = this._barista?.shots[0]?.id;
    const other = this._entryId && this._entryId !== event.entry_id;
    this._entryId = event.entry_id;
    const previous = this._barista && this._current;
    this._barista = event;
    const moved = event.shots[0]?.id > (newest ?? 0) || this._current.id !== previous?.id ||
      this._current.selected !== previous?.selected;
    if (other) {
      this._details.clear();
      this._draft = this._profileDraft = this._millDraft = this._shotDraft = null;
    }
    if (!event.shots.some((shot) => shot.id === this._shotDraft?.id)) this._shotDraft = null;
    if (this._profileDraft?.beans !== event.current) this._profileDraft = null;
    // Auch ohne Live-Kurve: Vielleicht lief der Bezug, während die Seite im Hintergrund war.
    if (moved || other) this._follow();
    if (this._live && event.shots[0]?.id !== newest) {
      clearTimeout(this._finish);
      this._live = null;
    }
    if (!event.shots.some((shot) => shot.id === this._selected)) this._selected = null;
    // Jede Änderung kann den Rat ändern, die Kurven bleiben gleich.
    for (const details of this._details.values()) details.stale = true;
    this._renderSoon();
  }

  /** Zeigen, was gerade dran ist. Was jemand schon eingetippt hat, geht dabei nicht verloren. */
  _follow() {
    if (this._shotDraft) {
      this._outdated = true;
      return;
    }
    this._selected = null;
  }

  /** Kurve und Rat eines Bezugs; fehlen sie noch, werden sie geholt. */
  _detail(shot) {
    if (!shot) return null;
    const known = this._details.get(shot.id);
    if (!known || known.stale) this._fetch(shot.id);
    return known?.curve ? known : null;
  }

  async _fetch(id) {
    const known = this._details.get(id) ?? {};
    const request = { ...known, stale: false };
    this._details.set(id, request);
    try {
      const details = await this._send("shot", { shot: id, language: this._language });
      if (this._details.get(id) !== request || request.stale) return;
      this._details.set(id, details);
      if (this._pressed) {
        this._waiting = true;
        return;
      }
      this._renderShot();
      this._renderAdvice();
    } catch {
      if (this._details.get(id) === request) this._details.delete(id); // inzwischen gelöscht oder Verbindung weg
    }
  }

  _send(command, data = {}) {
    return this._hass.connection.sendMessagePromise({
      type: `roxy/${command}`,
      entry_id: this._barista.entry_id,
      ...data,
    });
  }

  /** Befehl schicken. Das Ergebnis kommt über das Abo zurück. */
  async _do(command, data) {
    try {
      await this._send(command, data);
      return true;
    } catch (error) {
      const message = error?.code === "name_taken" ? this._t.nameTaken : this._t.failed;
      this.dispatchEvent(
        new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }),
      );
      return false;
    }
  }

  // ------------------------------------------------------------------ Hilfen

  /** Der angezeigte Bezug: der ausgewählte, sonst der letzte mit den Bohnen in der Mühle. */
  get _shot() {
    return this._barista?.shots.find((shot) => shot.id === this._selected) ?? this._latest;
  }

  /** Nie ein Bezug mit anderen Bohnen: Sonst gälte für die neuen, was zu den alten gehört. */
  get _latest() {
    return this._barista?.shots.find(
      (shot) => shot.beans === this._barista.current && shot.profile === this._current.selected,
    ) ?? null;
  }

  get _current() {
    return this._beans(this._barista.current);
  }

  _beans(id) {
    return this._barista.beans.find((beans) => beans.id === id);
  }

  _combination(beansId, profileId) {
    const beans = this._beans(beansId);
    const profile = beans?.profiles.find((p) => p.id === profileId);
    if (!profile) return "–";
    return profile.named || beans.profiles.length > 1 ? `${beans.name} · ${profile.name}` : beans.name;
  }

  get _currentName() {
    return this._combination(this._barista.current, this._current.selected);
  }

  _grinder(id) {
    return this._barista.grinders.find((grinder) => grinder.id === id);
  }

  /** Name der Mühle, wenn es etwas zu unterscheiden gibt. */
  _grinderName(id) {
    const grinder = this._grinder(id);
    return grinder && (grinder.named || this._barista.grinders.length > 1) ? grinder.name : null;
  }

  /** Raumklima in Kurzform, null ohne Messwerte. */
  _climate(room, words = false) {
    const facts = [
      room?.temp_c != null && `${this._number(room.temp_c)} °C`,
      room?.humidity != null && `${this._number(room.humidity, 0)} %${words ? ` ${this._t.humidity}` : ""}`,
    ].filter(Boolean);
    return facts.length ? facts.join(words ? " · " : ", ") : null;
  }

  _number(value, digits = 1) {
    return value.toLocaleString(this._language, { maximumFractionDigits: digits });
  }

  _taste(taste) {
    return this._hass.localize(`component.roxy.entity.select.taste.state.${taste}`) || taste;
  }

  _roast(roast) {
    return this._hass.localize(`component.roxy.entity.select.roast.state.${roast}`) || roast;
  }

  _when(iso, short = false) {
    const at = new Date(iso);
    const time = at.toLocaleTimeString(this._language, { hour: "2-digit", minute: "2-digit" });
    const midnight = new Date();
    midnight.setHours(0, 0, 0, 0);
    const yesterday = new Date(midnight);
    yesterday.setDate(yesterday.getDate() - 1);
    let day;
    if (at >= midnight) day = this._t.today;
    else if (at >= yesterday) day = this._t.yesterday;
    else day = at.toLocaleDateString(this._language, { day: "numeric", month: "numeric" });
    return short ? day : `${day}, ${time}`;
  }

  /** Inhalt eines Abschnitts tauschen, ohne dass Fokus oder Eingabe verloren gehen. */
  _swap(name, ...children) {
    const section = this._sections[name];
    const active = this.shadowRoot.activeElement;
    const key = section.contains(active) ? active.dataset.key : undefined;
    const typed = ["INPUT", "TEXTAREA"].includes(active?.tagName) ? active.value : undefined;
    section.replaceChildren(...children.flat().filter(Boolean));
    section.hidden = section.childElementCount === 0;
    if (key === undefined) return;
    const again = section.querySelector(`[data-key="${CSS.escape(key)}"]`);
    if (!again) return;
    if (typed !== undefined) again.value = typed;
    again.focus({ preventScroll: true });
  }

  _button(label, onclick, props = {}, ...children) {
    return el(
      "button",
      { type: "button", onclick, "data-key": props.key ?? label, ...props, key: undefined },
      ...(children.length ? children : [label]),
    );
  }

  /** Erst der zweite Klick löscht. */
  _deleteButton(key, label, question, action) {
    const asking = this._confirming === key;
    return this._button(
      asking ? question : label,
      () => {
        this._confirming = asking ? null : key;
        if (asking) action();
        else this._render();
      },
      { class: asking ? "danger" : "quiet", key },
    );
  }

  // ------------------------------------------------------------------ Aufbau

  _build() {
    this.attachShadow({ mode: "open" });
    const style = document.createElement("style");
    style.textContent = STYLE;
    this._sections = Object.fromEntries(
      ["header", "notice", "scale", "app", "beans", "advice", "rate", "shot", "history"].map((name) => [
        name,
        el(name === "header" ? "header" : "section", { class: name }),
      ]),
    );
    const { header, notice, scale, app, beans, advice, rate, shot, history } = this._sections;
    this.shadowRoot.addEventListener("pointerdown", (event) => {
      clearTimeout(this._releasing);
      this._pressed = Boolean(event.target.closest("button"));
    });
    this.shadowRoot.append(
      style,
      el(
        "ha-card",
        {},
        header,
        notice,
        scale,
        app,
        el(
          "div",
          { class: "body" },
          el("div", { class: "column" }, beans, advice, rate, history),
          el("div", { class: "column" }, shot),
        ),
      ),
    );
  }

  /** Neu aufbauen, aber keinen Knopf unter dem Finger austauschen: Sein Klick ginge verloren. */
  _renderSoon() {
    if (this._pressed) this._waiting = true;
    else this._render();
  }

  _release() {
    this._pressed = false;
    if (this._waiting) this._render();
  }

  _render() {
    this._waiting = false;
    if (!this.shadowRoot) return;
    this._renderHeader();
    this._renderScale();
    this._renderApp();
    this._renderBeans();
    this._renderShot();
    this._renderRate();
    this._renderAdvice();
    this._renderHistory();
  }

  _renderHeader() {
    const machine = this._machine;
    let state = "off";
    let label = this._t.off;
    if (machine?.paused) label = this._t.paused;
    else if (machine?.connected) {
      const degrees = machine.heater === null ? "" : ` · ${machine.heater} °C`;
      if (machine.brewing) [state, label] = ["brewing", this._t.brewing];
      else if (machine.ready) [state, label] = ["ready", this._t.ready + degrees];
      else if (machine.heater !== null) [state, label] = ["heating", this._t.heating + degrees];
      else [state, label] = ["heating", this._t.connected];
    } else if (machine?.status === "connecting") label = this._t.connecting;
    else if (machine && machine.status !== "not_found") {
      [state, label] = ["problem", this._t.noConnection];
    }
    // Meist ist die Maschine einfach aus. Erklären muss das nur, wer sie noch nie verbunden hat.
    const known = machine?.status === "not_found" && this._barista?.shots.length > 0;
    const hint = known ? null : machine?.hint;
    this._swap("notice", ...(hint ? [icon("info"), el("p", {}, hint)] : []));
    this._swap(
      "header",
      icon("cup"),
      el("h2", {}, "Roxy"),
      machine && el("span", { class: `status ${state}`, role: "status" }, label),
    );
  }

  /** Was die Waage gerade anzeigt. Ist sie aus, bleibt die Zeile weg. */
  _renderScale() {
    const scale = this._scale;
    if (scale?.retrying && !this._machine?.paused) {
      this._swap("scale", icon("scale"), el("span", { class: "facts" }, this._t.retryScale));
      return;
    }
    if (!scale?.connected) {
      this._swap("scale");
      return;
    }
    const time = scale.timer && `${Math.floor(scale.timer / 60)}:${String(Math.floor(scale.timer % 60)).padStart(2, "0")}`;
    const facts = [
      scale.flow !== null && `${this._number(scale.flow)} g/s`,
      time,
      scale.battery !== null && `${this._t.battery} ${scale.battery} %`,
    ];
    this._swap(
      "scale",
      icon("scale"),
      el("h3", {}, this._t.scale),
      el("strong", {}, scale.weight === null ? "–" : `${this._number(scale.weight)} g`),
      el("span", { class: "facts" }, facts.filter(Boolean).join(" · ")),
    );
  }

  /** Schalter für die Roxy-App: An heißt, Home Assistant gibt Maschine und Waage frei. */
  _renderApp() {
    const machine = this._machine;
    if (!machine || !this._barista?.may_change) {
      this._app = null;
      this._swap("app");
      return;
    }
    const { paused, resume_at: until } = machine;
    // Die Maschine meldet sich oft. Nur neu bauen, was sich geändert hat, sonst ginge ein Klick verloren.
    const app = JSON.stringify([paused, until, this._language]);
    if (app === this._app) return;
    this._app = app;
    const time = until && new Date(until).toLocaleTimeString(this._language, { hour: "2-digit", minute: "2-digit" });
    this._swap(
      "app",
      el(
        "div",
        {},
        el("h3", { id: "app" }, this._t.useApp),
        el("p", { class: "facts" }, !paused ? this._t.useAppHint : time ? this._t.until(time) : this._t.untilOff),
      ),
      this._button(
        this._t.useApp,
        () => this._do("release", { on: !paused }),
        { class: "switch", key: "app", role: "switch", "aria-checked": String(paused), "aria-labelledby": "app" },
        el("span"),
      ),
    );
  }

  // ------------------------------------------------------------------ Bohnen und Mühle

  _renderBeans() {
    if (!this._barista) {
      this._swap("beans", el("p", { class: "empty" }, this._t.notReady));
      return;
    }
    const { beans, current, may_change: mayChange } = this._barista;
    const recent = new Map();
    for (const shot of this._barista.shots) {
      if (!recent.has(shot.beans)) recent.set(shot.beans, recent.size);
    }
    const ordered = [...beans].sort((a, b) =>
      (recent.get(a.id) ?? recent.size) - (recent.get(b.id) ?? recent.size));
    const chips = ordered.map((b) =>
      this._button(b.name, () => this._do("beans/select", { beans: b.id, profile: b.selected }), {
        class: "chip",
        key: `beans-${b.id}`,
        "aria-pressed": String(b.id === current),
        disabled: !mayChange,
      }, el("span", { class: `bean ${b.roast ?? ""}` }), b.name),
    );
    if (mayChange) {
      chips.push(
        this._button(this._t.newBeans, () => this._edit({ name: "", roast: null }), {
          class: "chip add",
          key: "beans-add",
        }, icon("plus"), this._t.newBeans),
      );
    }
    this._swap(
      "beans",
      el("div", { class: "title" },
        el("h3", {}, this._t.next),
        el("span", { class: "facts", role: "status" }, this._barista.prepared
          ? `✓ ${this._t.prepared} · ${this._currentName}` : mayChange && this._t.prepare),
      ),
      el("div", { class: "chips", role: "group", "aria-label": this._t.beans }, chips),
      this._draft ? this._editor() : this._beanFacts(mayChange),
      this._profileDraft ? this._profileEditor() : this._profiles(mayChange),
      this._millDraft ? this._millEditor() : this._mill(mayChange),
    );
  }

  _beanFacts(mayChange) {
    const beans = this._current;
    const facts = [beans.name, beans.roast && this._roast(beans.roast), this._t.shots(beans.shots)];
    return el(
      "div",
      { class: "mill" },
      el(
        "div",
        { class: "facts" },
        el("span", {}, facts.filter(Boolean).join(" · ")),
        mayChange &&
          this._button(
            this._t.editBeans,
            () => this._edit({ id: beans.id, name: beans.named ? beans.name : "", roast: beans.roast }),
            { class: "round", key: "beans-edit", "aria-label": this._t.editBeans, title: this._t.editBeans },
            icon("edit"),
          ),
      ),
    );
  }

  _profiles(mayChange) {
    const { id: beans, profiles, selected } = this._current;
    const profile = profiles.find((p) => p.id === selected);
    const edit = (p) => {
      this._profileDraft = { beans, profile: p?.id, name: p?.named ? p.name : "", dose_g: p?.dose_g ?? null };
      this._confirming = null;
      this._renderBeans();
      this._sections.beans.querySelector("#profile-name")?.focus();
    };
    return [
      el("div", { class: "title" },
        el("h3", {}, this._t.profile),
        el("span", { class: "facts" },
          `${this._number(profile.dose_g ?? this._barista.default_dose)} g · ${this._t.shots(profile.shots)}`),
        mayChange && this._button(this._t.editProfile, () => edit(profile), {
          class: "round", key: "profile-edit", "aria-label": this._t.editProfile, title: this._t.editProfile,
        }, icon("edit")),
      ),
      el("div", { class: "chips", role: "group", "aria-label": this._t.profile },
        profiles.map((p) => this._button(p.name, () => this._do("beans/select", { beans, profile: p.id }), {
          class: "chip", key: `profile-${p.id}`, "aria-pressed": String(p.id === selected), disabled: !mayChange,
        })),
        mayChange && this._button(this._t.newProfile, () => edit(), {
          class: "chip add", key: "profile-add",
        }, icon("plus"), this._t.newProfile),
      ),
    ];
  }

  _profileEditor() {
    const draft = this._profileDraft;
    const { profiles } = this._current;
    const known = profiles.find((p) => p.id === draft.profile);
    const close = () => {
      this._profileDraft = null;
      this._confirming = null;
      this._renderBeans();
    };
    const save = async (event) => {
      event.preventDefault();
      if (await this._do("profile/set", draft)) close();
    };
    return el("form", { class: "editor", onsubmit: save },
      el("label", { for: "profile-name" }, known ? this._t.editProfile : this._t.newProfile),
      el("input", {
        id: "profile-name", type: "text", required: true, maxlength: 40, "data-key": "profile-name",
        placeholder: this._t.profilePlaceholder, value: draft.name, autocomplete: "off",
        oninput: (event) => (draft.name = event.target.value),
      }),
      el("label", { for: "profile-dose" }, this._t.profileDose),
      el("input", {
        id: "profile-dose", type: "number", min: 5, max: 40, step: 0.1, inputmode: "decimal",
        "data-key": "profile-dose", placeholder: this._number(this._barista.default_dose), value: draft.dose_g ?? "",
        oninput: (event) => (draft.dose_g = event.target.value === "" ? null : event.target.valueAsNumber),
      }),
      el("div", { class: "actions" },
        el("button", { type: "submit", class: "primary", "data-key": "profile-save" }, this._t.save),
        this._button(this._t.cancel, close, { class: "quiet" }),
        known && profiles.length > 1 && !known.shots &&
          this._deleteButton("profile", this._t.remove, this._t.really, async () => {
            if (await this._do("profile/delete", { beans: draft.beans, profile: known.id })) close();
          }),
      ),
    );
  }

  _mill(mayChange) {
    const { grind_step: step, grinders, grinder: used } = this._barista;
    const grind = this._grind ?? this._barista.grind;
    const grinder = this._grinder(used);
    const set = async (value) => {
      if (!Number.isFinite(value) || value < 0 || value === grind) return;
      // Sofort anzeigen, damit auch schnelle Klicks aufeinander aufbauen.
      this._grind = Math.round(value * 100) / 100;
      this._grinding++;
      this._renderBeans();
      await this._do("grind", { value: this._grind });
      if (--this._grinding) return;
      this._grind = null;
      this._renderSoon();
    };
    const edit = (draft) => {
      this._millDraft = draft;
      this._confirming = null;
      this._renderBeans();
      this._sections.beans.querySelector("#mill-name")?.focus();
    };
    return el(
      "div",
      { class: "mill" },
      el(
        "div",
        { class: "facts" },
        grinders.length > 1
          ? this._choice("mill", this._t.grinder, grinders, used, (id) =>
              this._do("grinder/select", { grinder: id }), !mayChange)
          : el("span", {}, grinder.named ? `${this._t.grinder} ${grinder.name}` : this._t.grinder),
        mayChange &&
          this._button(
            this._t.editGrinder,
            () => edit({ ...grinder, name: grinder.named ? grinder.name : "" }),
            { class: "round", key: "mill-edit", "aria-label": this._t.editGrinder, title: this._t.editGrinder },
            icon("edit"),
          ),
        mayChange &&
          this._button(
            this._t.newGrinder,
            () => edit({ name: "", grind_step: 1, finer_is_smaller: true }),
            { class: "round", key: "mill-add", "aria-label": this._t.newGrinder, title: this._t.newGrinder },
            icon("plus"),
          ),
      ),
      el(
        "div",
        { class: "stepper" },
        el("label", { for: "grind" }, this._t.grind),
        this._button("-", () => set(grind - step), {
          class: "round", "aria-label": this._t.grindDown, disabled: !mayChange || grind === null,
        }, icon("minus")),
        el("input", {
          id: "grind", type: "number", inputmode: "decimal", min: 0, max: 1000, step: "any",
          value: grind ?? "", placeholder: "–", "data-key": "grind", disabled: !mayChange,
          onchange: (event) => event.target.value !== "" && set(event.target.valueAsNumber),
        }),
        this._button("+", () => set(grind + step), {
          class: "round", "aria-label": this._t.grindUp, disabled: !mayChange || grind === null,
        }, icon("plus")),
      ),
    );
  }

  /** Auswahlliste für Bohnen oder Mühlen. */
  _choice(key, label, items, chosen, choose, disabled = false) {
    return el(
      "select",
      {
        id: key,
        "aria-label": label,
        title: label,
        "data-key": key,
        disabled,
        onchange: (event) => choose(Number(event.target.value)),
      },
      !items.some((item) => item.id === chosen) && el("option", { value: "", selected: true, disabled: true }, "–"),
      items.map((item) => el("option", { value: item.id, selected: item.id === chosen }, item.name)),
    );
  }

  _millEditor() {
    const draft = this._millDraft;
    const known = this._grinder(draft.id);
    const close = () => {
      this._millDraft = null;
      this._confirming = null;
      this._renderBeans();
    };
    const save = async (event) => {
      event.preventDefault();
      const data = {};
      // Nur schicken, was sich geändert hat: Sonst gälten die Einstellungen der Integration nicht mehr.
      for (const key of ["grind_step", "finer_is_smaller"]) {
        if (!known || draft[key] !== known[key]) data[key] = draft[key];
      }
      const done = known
        ? await this._do("grinder/update", { grinder: known.id, name: draft.name, ...data })
        : await this._do("grinder/add", { name: draft.name, ...data });
      if (done) close();
    };
    return el(
      "form",
      { class: "editor", onsubmit: save },
      el("label", { for: "mill-name" }, this._t.grinder),
      el("input", {
        id: "mill-name", type: "text", maxlength: 40, autocomplete: "off", "data-key": "mill-name",
        placeholder: this._t.grinderPlaceholder, value: draft.name,
        oninput: (event) => (draft.name = event.target.value),
      }),
      el("label", { for: "mill-step" }, this._t.grindStep),
      el("input", {
        id: "mill-step", type: "number", inputmode: "decimal", min: 0.01, max: 100, step: "any", required: true,
        "data-key": "mill-step", value: draft.grind_step,
        oninput: (event) => (draft.grind_step = event.target.valueAsNumber),
      }),
      this._segments(
        this._t.direction,
        [[true, this._t.finerSmaller], [false, this._t.finerLarger]],
        draft.finer_is_smaller,
        (smaller) => {
          draft.finer_is_smaller = smaller;
          this._renderBeans();
        },
      ),
      el(
        "div",
        { class: "actions" },
        el("button", { type: "submit", class: "primary", "data-key": "mill-save" }, this._t.save),
        this._button(this._t.cancel, close, { class: "quiet", key: "mill-cancel" }),
        known &&
          this._barista.grinders.length > 1 &&
          this._deleteButton("grinder", this._t.remove, this._t.removeGrinder(known.shots), () => {
            close();
            this._do("grinder/delete", { grinder: known.id });
          }),
      ),
    );
  }

  _edit(draft) {
    this._draft = draft;
    this._confirming = null;
    this._renderBeans();
    this._sections.beans.querySelector("#name")?.focus();
  }

  _editor() {
    const draft = this._draft;
    const known = this._beans(draft.id);
    const close = () => {
      this._draft = null;
      this._confirming = null;
      this._renderBeans();
    };
    const save = async (event) => {
      event.preventDefault();
      const { id, name, roast } = this._draft;
      const done = id
        ? await this._do("beans/update", { beans: id, name, roast })
        : await this._do("beans/add", { name, roast });
      if (done) close();
    };
    return el(
      "form",
      { class: "editor", onsubmit: save },
      el("label", { for: "name" }, this._t.name),
      el("input", {
        id: "name", type: "text", maxlength: 40, autocomplete: "off", "data-key": "name",
        placeholder: this._t.namePlaceholder, value: draft.name,
        oninput: (event) => (draft.name = event.target.value),
      }),
      this._segments(
        this._hass.localize("component.roxy.entity.select.roast.name") || "Roast",
        [[null, this._roast("unspecified")], ...ROASTS.map((roast) => [roast, this._roast(roast)])],
        draft.roast,
        (roast) => {
          draft.roast = roast;
          this._renderBeans();
        },
      ),
      known?.shots > 0 && el(
        "p",
        { class: "facts" },
        `${this._t.renames(known.shots)} `,
        this._button(this._t.newBeans, () => this._edit({ name: "", roast: null }), { class: "link", key: "other-beans" }),
      ),
      el(
        "div",
        { class: "actions" },
        el("button", { type: "submit", class: "primary", "data-key": "save" }, this._t.save),
        this._button(this._t.cancel, close, { class: "quiet" }),
        known &&
          this._deleteButton("beans", this._t.remove, this._t.removeBeans(known.shots), () => {
            close();
            this._do("beans/delete", { beans: known.id });
          }),
      ),
    );
  }

  _segments(label, options, chosen, choose) {
    return el(
      "div",
      { class: "segments", role: "group", "aria-label": label },
      options.map(([value, text]) =>
        this._button(text, () => choose(value), {
          key: `${label}-${value}`,
          "aria-pressed": String(value === chosen),
        }),
      ),
    );
  }

  // ------------------------------------------------------------------ Bezug

  _renderShot() {
    if (this._pressed && this._sections.shot.querySelector("form")) {
      this._waiting = true;
      return;
    }
    if (!this._barista) {
      this._swap("shot");
      return;
    }
    if (this._live && !this._shotDraft) {
      this._renderLive();
      return;
    }
    const shot = this._shot;
    const notes = [
      this._machine?.paused && el("p", { class: "facts" }, this._t.notRecording),
      this._assignment(this._selected ? shot : this._barista.shots[0]),
      this._misplaced(),
    ];
    if (!shot) {
      const any = this._barista.shots.length > 0;
      this._swap(
        "shot",
        ...notes,
        el("p", { class: "empty" }, any ? this._t.noShotWith(this._currentName) : this._t.noShot),
      );
      return;
    }
    const latest = shot === this._latest;
    const newest = shot === this._barista.shots[0];
    const good = this._reference(shot.beans, shot.profile, shot.grinder, shot.id);
    const facts = [
      this._grinderName(shot.grinder),
      shot.grind !== null && `${this._t.grind} ${this._number(shot.grind, 2)}`,
      `${this._t.dose} ${this._number(shot.dose)} g`,
      `${this._t.target} ${this._number(shot.temp)} °C`,
      this._climate(shot.room) && `${this._t.room} ${this._climate(shot.room)}`,
    ];
    const curve = this._detail(shot)?.curve;
    this._swap(
      "shot",
      ...notes,
      el(
        "div",
        { class: "title" },
        el("h3", {}, newest ? this._t.lastShot : latest ? this._t.lastShotWith : this._t.earlierShot),
        el("span", { class: "when" }, this._when(shot.at)),
        !latest &&
          this._button(this._t.backTo(this._currentName), () => this._select(null), { class: "quiet", key: "back" }),
      ),
      el("p", { class: "facts" }, el("strong", {}, this._combination(shot.beans, shot.profile)), ` · ${facts.filter(Boolean).join(" · ")}`),
      shot.saved && this._shotDraft?.id !== shot.id && this._savedAs(shot),
      !shot.complete && el("p", { class: "facts" }, this._t.incomplete),
      this._tiles(
        [this._t.time, `${this._number(shot.duration, 0)} s`, good && `${this._number(good.duration, 0)} s`],
        [this._t.cup, `${this._number(shot.weight, 0)} g`, good && `${this._number(good.weight, 0)} g`],
        [this._t.ratio, `1:${this._number(shot.ratio)}`, good && `1:${this._number(good.ratio)}`],
        [this._t.pressure, `${this._number(shot.pressure)} bar`, good && `${this._number(good.pressure)} bar`],
      ),
      curve
        ? this._chart({ curve, target: shot.target, range: shot.good_range, good, shot })
        : el("div", { class: "chart loading" }),
      curve && this._table(curve),
      this._barista.may_change && (this._shotDraft?.id === shot.id ? this._shotEditor(shot) : this._shotActions(shot)),
    );
  }

  _renderLive() {
    const { curve, target } = this._live;
    const last = (key) => curve[key].at(-1) ?? 0;
    const { beans, profile, grinder } = this._live;
    const good = this._reference(beans, profile, grinder);
    this._swap(
      "shot",
      el(
        "div",
        { class: "title" },
        el("h3", {}, this._t.brewing),
        el("span", { class: "when" }, this._combination(beans, profile)),
      ),
      this._tiles(
        [this._t.time, `${this._number(last("time_s"), 0)} s`, good && `${this._number(good.duration, 0)} s`],
        [this._t.cup, `${this._number(last("weight"), 0)} g`, `${this._t.target} ${this._number(target, 0)} g`, true],
        [this._t.flow, `${this._number(last("flow"))} ml/s`, null],
        [this._t.pressure, `${this._number(last("pressure"))} bar`, good && `${this._number(good.pressure)} bar`],
      ),
      this._chart({ curve, target, range: good?.good_range, good, live: true }),
    );
  }

  /** Der letzte gute Bezug mit diesen Bohnen und dieser Mühle als Vergleich. */
  _reference(beansId, profileId, grinderId, except) {
    const good = this._beans(beansId)?.good ?? [];
    return this._barista.shots.find(
      ({ id, profile, grinder }) => id !== except && profile === profileId && grinder === grinderId && good.includes(id),
    );
  }

  _tiles(...tiles) {
    return el(
      "dl",
      { class: "tiles" },
      tiles.map(([label, value, reference, plain]) =>
        el(
          "div",
          {},
          el("dt", {}, label),
          el("dd", {}, value),
          el("dd", { class: "reference" }, reference ? (plain ? reference : `${this._t.template} ${reference}`) : " "),
        ),
      ),
    );
  }

  /** Ein Tipp ordnet genau die gezeigte Tasse zu, unabhängig von der Vorauswahl. */
  _assignment(shot) {
    if (!shot || shot.confirmed || this._shotDraft || !this._barista.may_change) return null;
    const assign = (beans, profile) => this._do("shot/assign", { shot: shot.id, beans, profile });
    const options = this._barista.beans.flatMap((b) => b.profiles
      .filter((p) => b.id !== shot.beans || p.id !== shot.profile)
      .map((p) => this._button(this._combination(b.id, p.id), () => assign(b.id, p.id), {
        class: "chip", key: `assign-${shot.id}-${b.id}-${p.id}`,
      })));
    return el("div", { class: "assignment" },
      el("div", { class: "title" }, el("h3", {}, this._t.assign), el("span", { class: "when" }, this._when(shot.at))),
      el("div", { class: "chips" },
        this._button(`${this._t.confirm} · ${this._combination(shot.beans, shot.profile)}`,
          () => assign(shot.beans, shot.profile), { class: "primary", key: `confirm-${shot.id}` }),
        options,
      ),
    );
  }

  /** Gerade bezogen und erst danach die Bohnen umgestellt? Dann steht der Bezug bei den falschen. */
  _misplaced() {
    const { shots, current, may_change: mayChange } = this._barista;
    const shot = shots[0];
    if (!mayChange || !shot?.confirmed || shot.saved || this._shotDraft || this._selected ||
        (shot.beans === current && shot.profile === this._current.selected)) return null;
    if (Date.now() - new Date(shot.at) > RECENT_MS) return null;
    return el(
      "div",
      { class: "hint" },
      el("p", {}, this._t.misplaced(this._when(shot.at), this._combination(shot.beans, shot.profile))),
      this._button(
        this._t.belongsTo(this._currentName),
        () => this._do("shot/update", { shot: shot.id, beans: current, profile: this._current.selected }),
        { class: "outline", key: "misplaced" },
      ),
    );
  }

  _shotActions(shot) {
    const edit = (keep) => {
      const { id, beans, profile, grinder, grind } = shot;
      this._shotDraft = {
        id, keep, beans, profile, grinder, grind, name: shot.name ?? "", note: shot.note ?? "", changed: new Set(),
      };
      this._selected = id; // Beim Bearbeiten bleibt es dieser, auch wenn er zu anderen Bohnen kommt.
      this._outdated = false;
      this._confirming = null;
      this._renderShot();
      this._sections.shot.querySelector(keep ? "#shot-name" : "form select, form input")?.focus();
    };
    return el(
      "div",
      { class: "actions" },
      this._button(shot.saved ? this._t.editShot : this._t.saveShot, () => edit(true), {
        class: "outline",
        key: "shot-save",
      }),
      this._button(
        this._t.repeatShot,
        async () => {
          if (!(await this._do("shot/repeat", { shot: shot.id }))) return;
          this._select(null);
          this._sections.advice.scrollIntoView({ block: "nearest", behavior: "smooth" });
        },
        { class: "outline", key: "shot-repeat" },
      ),
      !shot.saved && this._button(this._t.correctShot, () => edit(false), { class: "quiet", key: "shot-correct" }),
      this._deleteButton(`shot-${shot.id}`, this._t.removeShot, this._t.really, () =>
        this._do("shot/delete", { shot: shot.id }),
      ),
    );
  }

  _savedAs(shot) {
    return el(
      "div",
      { class: "saved" },
      icon("star"),
      el(
        "div",
        {},
        el("strong", {}, shot.name ?? this._t.saved),
        shot.note && el("p", { class: "note" }, shot.note),
      ),
    );
  }

  /** Womit der Bezug lief und, wenn er bleiben soll, Name und Notiz. Es gilt erst mit „Speichern“. */
  _shotEditor(shot) {
    const draft = this._shotDraft;
    const { beans, grinders } = this._barista;
    const close = (saved = false) => {
      if (draft !== this._shotDraft) return;
      this._shotDraft = null;
      if (this._outdated && !saved) this._selected = null;
      this._outdated = false;
      this._render();
    };
    const change = (key, value) => {
      draft[key] = value;
      draft.changed.add(key);
    };
    const submit = async (data) => {
      if (draft.saving || this._shotDraft !== draft) return;
      draft.saving = true;
      draft.failed = false;
      this._renderSoon();
      if (await this._do("shot/update", { shot: draft.id, ...data })) {
        close(true);
      } else {
        draft.saving = false;
        draft.failed = true;
        this._renderSoon();
      }
    };
    const save = (event) => {
      event.preventDefault();
      const data = draft.keep ? { saved: true } : {};
      // Parallele Änderungen auf einer anderen Karte nicht mit alten Werten überschreiben.
      for (const key of draft.changed) data[key] = draft[key];
      submit(data);
    };
    const profiles = this._beans(draft.beans)?.profiles ?? [];
    return el(
      "form",
      { class: "editor", onsubmit: save, inert: draft.saving, "aria-busy": String(Boolean(draft.saving)) },
      draft.keep && [
        el("label", { for: "shot-name" }, this._t.shotName),
        el("input", {
          id: "shot-name", type: "text", maxlength: 40, autocomplete: "off", "data-key": "shot-name",
          placeholder: this._t.shotPlaceholder, value: draft.name,
          oninput: (event) => change("name", event.target.value),
        }),
      ],
      beans.length > 1 && [
        el("label", { for: "shot-beans" }, this._t.beansOfShot),
        this._choice("shot-beans", this._t.beansOfShot, beans, draft.beans, (id) => {
          change("beans", id);
          change("profile", this._beans(id).selected);
          this._renderShot();
        }),
      ],
      profiles.length > 0 && [
        el("label", { for: "shot-profile" }, this._t.profile),
        this._choice("shot-profile", this._t.profile, profiles, draft.profile, (id) => {
          change("beans", draft.beans);
          change("profile", id);
        }),
      ],
      grinders.length > 1 && [
        el("label", { for: "shot-grinder" }, this._t.grinder),
        this._choice("shot-grinder", this._t.grinder, grinders, draft.grinder, (id) => change("grinder", id)),
      ],
      el("label", { for: "shot-grind" }, this._t.grind),
      el("input", {
        id: "shot-grind", type: "number", inputmode: "decimal", min: 0, max: 1000, step: "any",
        "data-key": "shot-grind", placeholder: "–", value: draft.grind ?? "",
        oninput: (event) => change("grind", event.target.value === "" ? null : event.target.valueAsNumber),
      }),
      draft.keep && [
        el("label", { for: "shot-note" }, this._t.note),
        el("textarea", {
          id: "shot-note", rows: 2, maxlength: 1000, "data-key": "shot-note",
          placeholder: this._t.notePlaceholder, value: draft.note,
          oninput: (event) => change("note", event.target.value),
        }),
      ],
      draft.failed && el("p", { role: "alert" }, this._t.retrySave),
      el(
        "div",
        { class: "actions" },
        el("button", { type: "submit", class: "primary", "data-key": "shot-submit", disabled: draft.saving },
          draft.saving ? this._t.saving : this._t.save),
        this._button(this._t.cancel, () => close(), { class: "quiet", key: "shot-cancel", disabled: draft.saving }),
        shot.saved && this._button(this._t.unsaveShot, () => submit({ saved: false }), {
          class: "quiet", disabled: draft.saving,
        }),
      ),
    );
  }

  _table(curve) {
    const rows = [];
    let next = 0;
    curve.time_s.forEach((time, i) => {
      if (time < next && i < curve.time_s.length - 1) return;
      next = time + 2;
      rows.push(
        el(
          "tr",
          {},
          [time, curve.pressure[i], curve.flow[i], curve.weight[i], curve.temp[i]].map((value) =>
            el("td", {}, value.toLocaleString(this._language, { minimumFractionDigits: 1, maximumFractionDigits: 1 })),
          ),
        ),
      );
    });
    const heads = [
      "s", `${this._t.pressure} (bar)`, `${this._t.flow} (ml/s)`, `${this._t.cup} (g)`, `${this._t.brewTemp} (°C)`,
    ];
    return el(
      "details",
      { open: this._tableOpen, ontoggle: (event) => (this._tableOpen = event.target.open) },
      el("summary", { "data-key": "table" }, this._t.table),
      el(
        "table",
        {},
        el("thead", {}, el("tr", {}, heads.map((head) => el("th", { scope: "col" }, head)))),
        el("tbody", {}, rows),
      ),
    );
  }

  // ------------------------------------------------------------------ Kurve

  /**
   * Druck, Fluss, Gewicht und Brühtemperatur untereinander mit gemeinsamer Zeitachse. Jede Größe hat ihre eigene
   * Skala; zwei Achsen in einem Bild würden Zusammenhänge vortäuschen.
   */
  _chart({ curve, target, range, good, live }) {
    const reference = good && this._detail(good)?.curve;
    const width = Math.max(this._width, 220);
    const left = 28;
    const right = width - 6;
    const end = (c) => c?.time_s.at(-1) ?? 0;
    const longest = Math.max(end(curve), end(reference), live ? 30 : 10);
    const step = [5, 10, 15, 30, 60, 120].find((s) => longest / s <= width / 60) ?? 300;
    const x = (t) => left + (t / longest) * (right - left);
    const most = (key) => Math.max(0, ...curve[key], ...(reference?.[key] ?? []));

    const panels = [
      {
        key: "pressure", name: this._t.pressure, unit: "bar", height: 104,
        scale: scaleFor(Math.max(most("pressure"), 9), [[9, 3], [12, 3], [15, 5]]),
      },
      {
        key: "flow", name: this._t.flow, unit: "ml/s", height: 64,
        scale: scaleFor(most("flow"), [[2, 1], [4, 2], [6, 3], [10, 5]]),
      },
      {
        key: "weight", name: this._t.cup, unit: "g", height: 80,
        scale: scaleFor(Math.max(most("weight"), target), [[20, 10], [40, 20], [60, 20], [80, 40], [100, 50]]),
      },
    ];
    if (curve.temp?.length) {
      panels.push({
        key: "temp", name: this._t.brewTemp, unit: "°C", height: 100,
        scale: temperatureScale(curve, reference),
      });
    }
    let top = 0;
    for (const panel of panels) {
      panel.top = top + 24;
      panel.bottom = panel.top + panel.height;
      const { bottom = 0, top: max } = panel.scale;
      panel.y = (value) => panel.bottom - ((Math.min(value, max) - bottom) / (max - bottom)) * panel.height;
      top = panel.bottom + 8;
    }
    const height = top + 14;

    const root = svg("svg", {
      viewBox: `0 0 ${width} ${height}`, width, height, tabindex: 0, role: "img",
      "aria-label": this._t.chart, "data-key": "chart",
    });
    const line = (c, panel, name) => {
      const points = c.time_s.map((t, i) => `${x(t).toFixed(1)},${panel.y(c[panel.key][i]).toFixed(1)}`);
      return svg("polyline", { points: points.join(" "), class: name });
    };
    for (const panel of panels) {
      if (range?.measure === panel.key) {
        const from = panel.y(range.from);
        const to = panel.y(range.to);
        root.append(svg("rect", { x: left, y: to, width: right - left, height: from - to, class: "range" }));
      }
      for (let value = panel.scale.bottom ?? 0; value <= panel.scale.top; value += panel.scale.step) {
        const y = panel.y(value);
        root.append(
          svg("line", { x1: left, x2: right, y1: y, y2: y, class: value ? "grid" : "axis" }),
          svg("text", { x: left - 6, y: y + 4, class: "tick end" }, this._number(value)),
        );
      }
      if (range?.measure === panel.key) {
        const label = `${this._t.good} ${this._number(range.from)}–${this._number(range.to)}`;
        root.append(svg("text", { x: right - 4, y: panel.y(range.to) + 13, class: "tick end" }, label));
      }
      if (panel.key === "weight" && target) {
        const y = panel.y(target);
        root.append(
          svg("line", { x1: left, x2: right, y1: y, y2: y, class: "target" }),
          svg("text", { x: left + 6, y: y - 5, class: "tick" }, `${this._t.target} ${this._number(target, 0)} g`),
        );
      }
      if (panel.key === "temp" && curve.temp_target.length) {
        // Profilwechsel als Stufe zeichnen. Die Solltemperatur springt, der Fühler folgt.
        const points = curve.time_s.map((t, i) => {
          const y = panel.y(curve.temp_target[i]);
          return i ? `H${x(t)}V${y}` : `M${left},${y}`;
        });
        root.append(svg("path", { d: points.join(" "), class: "target temperature" }));
      }
      if (reference?.[panel.key]?.length) root.append(line(reference, panel, "good"));
      root.append(line(curve, panel, "this"));
      root.append(svg("text", { x: 0, y: panel.top - 9, class: "name" }, panel.name));
      panel.readout = svg("text", { x: right, y: panel.top - 9, class: "readout" });
      root.append(panel.readout);
      panel.dot = svg("circle", { r: 4, class: "dot" });
      root.append(panel.dot);
    }
    const bottom = panels.at(-1).bottom;
    for (let t = 0; t <= longest; t += step) {
      const anchor = t === 0 ? "" : x(t) > right - 14 ? " end" : " middle";
      root.append(svg("text", { x: x(t), y: bottom + 16, class: `tick${anchor}` }, t ? `${t} s` : "0"));
    }
    const cursor = svg("line", { y1: panels[0].top, y2: bottom, class: "cursor" });
    root.append(cursor);

    // Ablesen: Der Zeiger sucht sich den nächsten Zeitpunkt, die Werte stehen über den Kurven.
    const show = (index) => {
      root.classList.toggle("reading", index !== null);
      const i = index ?? curve.time_s.length - 1;
      const t = curve.time_s[i] ?? 0;
      cursor.setAttribute("x1", x(t));
      cursor.setAttribute("x2", x(t));
      for (const panel of panels) {
        const value = curve[panel.key][i] ?? 0;
        panel.dot.setAttribute("cx", x(t));
        panel.dot.setAttribute("cy", panel.y(value));
        let text = "";
        if (panel.key === "temp") {
          text = `${this._number(value)} °C`;
          if (curve.temp_target[i] != null) text += ` · ${this._t.target} ${this._number(curve.temp_target[i])} °C`;
        } else if (index !== null) {
          text = `${this._number(value)} ${panel.unit}`;
          if (reference && t <= end(reference)) {
            text += ` (${this._t.template} ${this._number(reference[panel.key][nearest(reference.time_s, t)])})`;
          }
          if (panel === panels[0]) text = `${this._number(t)} s: ${text}`;
        } else if (!live) {
          text = panel.unit;
        }
        panel.readout.textContent = text;
      }
      this._cursor = index;
    };
    const follow = (event) => {
      const box = root.getBoundingClientRect();
      const px = ((event.clientX - box.left) / box.width) * width;
      show(nearest(curve.time_s, ((px - left) / (right - left)) * longest));
    };
    if (!live) {
      root.addEventListener("pointermove", follow);
      root.addEventListener("pointerdown", follow);
      root.addEventListener("pointerleave", () => show(null));
      root.addEventListener("blur", () => show(null));
      root.addEventListener("keydown", (event) => {
        const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
        if (!move) return;
        event.preventDefault();
        const from = this._cursor ?? (move > 0 ? -1 : curve.time_s.length);
        show(Math.max(0, Math.min(curve.time_s.length - 1, from + move)));
      });
    }
    show(null);

    const legend = reference && el(
      "p",
      { class: "legend" },
      el("span", { class: "key this" }, this._t.thisShot),
      el("span", { class: "key good" }, `${this._t.lastGood} (${this._when(good.at, true)})`),
    );
    return el("div", { class: `chart${live ? " live" : ""}` }, legend, root);
  }

  // ------------------------------------------------------------------ Bewertung und Rat

  _renderRate() {
    const shot = this._shot;
    if (!shot || this._live || !this._barista.may_change) {
      this._swap("rate");
      return;
    }
    const rate = (taste, strength) => this._do("rate", { shot: shot.id, taste, strength });
    this._swap(
      "rate",
      el("h3", {}, this._t.howWasIt),
      shot !== this._barista.shots[0] &&
        el("p", { class: "facts" }, `${this._when(shot.at)} · ${this._combination(shot.beans, shot.profile)}`),
      el(
        "div",
        { class: "chips" },
        TASTES.map((taste) =>
          this._button(this._taste(taste), () => rate(taste === shot.taste ? null : taste, "normal"), {
            class: "chip",
            key: `taste-${taste}`,
            "aria-pressed": String(taste === shot.taste),
          }),
        ),
      ),
      shot.taste && shot.taste !== "good" && [
        el("p", { class: "facts" }, this._t.howMuch),
        this._segments(
          this._t.howMuch,
          ["mild", "normal", "strong"].map((strength) => [strength, this._t[strength]]),
          shot.strength,
          (strength) => rate(shot.taste, strength),
        ),
      ],
    );
  }

  _renderAdvice() {
    const shot = this._shot;
    if (!this._barista) {
      this._swap("advice");
      return;
    }
    const older = shot && shot !== this._latest;
    const repeated = older ? null : this._barista.shots.find(({ id }) => id === this._barista.repeat);
    const { headline, text } = (older ? this._detail(shot) : this._barista) ?? {};
    if (!headline) {
      this._swap("advice");
      return;
    }
    this._swap(
      "advice",
      el("h3", {}, `${this._t.barista} · ${older ? this._t.onThisShot : this._t.next}`),
      el("p", { class: "headline" }, headline),
      el("p", {}, text),
      repeated?.note && el("p", { class: "note facts" }, repeated.note),
      repeated && this._barista.may_change &&
        el("div", { class: "actions" },
          this._button(this._t.stopRepeating, () => this._do("shot/repeat", { shot: null }), { class: "outline" })),
      !older && this._climate(this._room) &&
        el("p", { class: "facts" }, `${this._t.roomNow}: ${this._climate(this._room, true)}`),
    );
  }

  // ------------------------------------------------------------------ Verlauf

  _select(id) {
    if (this._shotDraft) {
      this._sections.shot.querySelector("form")?.scrollIntoView({ block: "nearest" });
      this.dispatchEvent(new CustomEvent("hass-notification", {
        detail: { message: this._t.finishEdit }, bubbles: true, composed: true,
      }));
      return;
    }
    this._selected = id;
    this._shotDraft = null;
    this._outdated = false;
    this._confirming = null;
    this._render();
    if (this._sections.shot.getBoundingClientRect().top < 0) {
      this._sections.shot.scrollIntoView({ block: "start", behavior: "smooth" });
    }
  }

  _renderHistory() {
    const { shots = [], beans = [], current } = this._barista ?? {};
    if (!shots.length) {
      this._swap("history");
      return;
    }
    const filters = [
      ["all", this._t.all, () => true],
      beans.length > 1 && ["beans", this._t.theseBeans, (shot) => shot.beans === current],
      this._current.profiles.length > 1 &&
        ["profile", this._t.thisProfile, (shot) => shot.beans === current && shot.profile === this._current.selected],
      shots.some((shot) => !shot.confirmed) && ["pending", this._t.pending, (shot) => !shot.confirmed],
      shots.some((shot) => shot.saved) && ["saved", this._t.saved, (shot) => shot.saved],
    ].filter(Boolean);
    const [active, , matches] = filters.find(([key]) => key === this._filter) ?? filters[0];
    this._filter = active;
    const shown = shots.filter(matches);
    const filter = (key) => {
      this._filter = key;
      this._rows = HISTORY_ROWS;
      this._renderHistory();
    };
    this._swap(
      "history",
      el(
        "div",
        { class: "title" },
        el("h3", {}, this._t.history),
        filters.length > 1 && this._segments(this._t.history, filters, active, filter),
      ),
      el("ul", {}, shown.slice(0, this._rows).map((shot) => this._row(shot))),
      shown.length > this._rows &&
        this._button(this._t.more, () => {
          this._rows += 20;
          this._renderHistory();
        }, { class: "quiet" }),
    );
  }

  _row(shot) {
    const facts = [
      this._grinderName(shot.grinder),
      shot.grind !== null && `${this._t.grind} ${this._number(shot.grind, 2)}`,
      `1:${this._number(shot.ratio)}`,
      `${this._number(shot.duration, 0)} s`,
      `${this._number(shot.pressure)} bar`,
    ];
    return el(
      "li",
      {},
      this._button(
        String(shot.id),
        () => this._select(shot.id),
        { class: "row", key: `row-${shot.id}`, "aria-current": shot === this._shot ? "true" : undefined },
        el(
          "span",
          { class: "main" },
          shot.saved && icon("star"),
          !shot.confirmed && el("strong", { class: "pending" }, `${this._t.pending} · `),
          shot.name && el("strong", {}, `${shot.name} · `),
          `${this._when(shot.at)} · ${this._combination(shot.beans, shot.profile)}`,
        ),
        el("span", { class: `taste ${shot.taste === "good" ? "good" : ""}` },
          shot.taste ? this._taste(shot.taste) : this._t.unrated),
        el("span", { class: "facts" }, facts.filter(Boolean).join(" · ")),
      ),
      !shot.saved && this._barista.may_change && this._button(this._t.saveShot, () =>
        this._do("shot/update", { shot: shot.id, saved: true }), {
          class: "round", key: `save-${shot.id}`, title: this._t.saveShot,
          "aria-label": `${this._t.saveShot} · ${this._when(shot.at)} · ${this._combination(shot.beans, shot.profile)}`,
        }, icon("star")),
    );
  }
}

/** Seite „Roxy“ in der Seitenleiste: dieselbe Karte, nur breiter. */
class RoxyBaristaPanel extends HTMLElement {
  connectedCallback() {
    if (this._card) return;
    const style = document.createElement("style");
    style.textContent = PANEL_STYLE;
    this._menu = el(
      "button",
      {
        type: "button",
        class: "menu",
        onclick: () => this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })),
      },
      icon("menu"),
    );
    this._card = document.createElement("roxy-barista-card");
    this._card.setConfig({});
    this.attachShadow({ mode: "open" }).append(
      style,
      el("div", { class: "bar" }, this._menu, "Barista"),
      el("main", {}, this._card),
    );
    this._update();
  }

  set hass(hass) {
    this._hass = hass;
    this._update();
  }

  set narrow(narrow) {
    this.toggleAttribute("narrow", Boolean(narrow));
  }

  _update() {
    if (!this._card || !this._hass) return;
    this._card.hass = this._hass;
    this._menu.setAttribute("aria-label", this._card._t.menu);
  }
}

const STYLE = `
:host {
  display: block;
  --ink: var(--primary-text-color, #191919);
  --soft: var(--secondary-text-color, #666);
  --line: var(--divider-color, #e7e7e7);
  --surface: var(--ha-card-background, var(--card-background-color, #fff));
  --accent: var(--primary-color, #257de0);
  --on-accent: var(--text-primary-color, #fff);
  --series: #257de0;
  --good: #0aac23;
  --warning: #fbb315;
  --danger: var(--error-color, #dc3c3d);
  --bean-light: #c08a55;
  --bean-medium: #8a5a33;
  --bean-dark: #4a2c1a;
}
:host([dark]) { --series: #338ced; --bean-light: #d3a06c; --bean-medium: #a06d42; --bean-dark: #6f4830; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
ha-card {
  display: block;
  container-type: inline-size;
  color: var(--ink);
  background: var(--surface);
  font-size: 14px;
  line-height: 1.5;
}
h2, h3, p, dl, dd, ul { margin: 0; padding: 0; }
h2 { font-size: 20px; font-weight: 600; flex: 1; }
h3 { font-size: 13px; font-weight: 500; color: var(--soft); }
.facts, .when, .empty { color: var(--soft); }
.icon { width: 20px; height: 20px; fill: currentColor; flex: none; }

header { display: flex; align-items: center; gap: 10px; padding: 16px 16px 0; }
header .icon { width: 24px; height: 24px; }
.status { display: flex; align-items: center; gap: 8px; color: var(--soft); text-align: end; }
.status::before { content: ""; width: 10px; height: 10px; border-radius: 50%; background: var(--line); flex: none; }
.status.ready::before { background: var(--good); }
.status.heating::before { background: var(--warning); }
.status.problem::before { background: var(--danger); }
.status.brewing::before { background: var(--accent); animation: pulse 1.2s ease-in-out infinite; }
@keyframes pulse { 50% { opacity: .3; } }
@media (prefers-reduced-motion: reduce) { .status::before { animation: none !important; } }

section.notice {
  flex-direction: row; margin: 16px 16px 0; padding: 12px; border-radius: 12px;
  background: color-mix(in srgb, var(--warning) 16%, transparent);
}

section.scale {
  flex-flow: row wrap; align-items: center; gap: 4px 10px; margin: 16px 16px 0; padding: 10px 12px;
  border: 1px solid var(--line); border-radius: 12px; font-variant-numeric: tabular-nums;
}
section.app {
  flex-direction: row; align-items: center; justify-content: space-between; gap: 16px; margin: 16px 16px 0;
}
.app h3 { color: var(--ink); font-size: 14px; }
.app .facts { font-size: 12px; }
.switch { flex: none; width: 52px; height: 32px; padding: 3px; border-radius: 16px; border: 1px solid var(--soft); }
.switch span { display: block; width: 24px; height: 24px; border-radius: 50%; background: var(--soft); transition: transform .15s; }
.switch[aria-checked="true"] { background: var(--accent); border-color: var(--accent); }
.switch[aria-checked="true"] span { background: var(--on-accent); transform: translateX(20px); }
@media (prefers-reduced-motion: reduce) { .switch span { transition: none; } }
.scale .icon { color: var(--soft); }
.scale strong { font-size: 20px; font-weight: 600; line-height: 1.3; }
.scale .facts { margin-inline-start: auto; }

.body { display: flex; flex-direction: column; gap: 24px; padding: 16px; }
.column { display: contents; }
section { min-width: 0; display: flex; flex-direction: column; gap: 10px; }
.beans { order: 1; } .shot { order: 2; } .rate { order: 3; } .advice { order: 4; } .history { order: 5; }
@container (min-width: 760px) {
  .body { flex-direction: row; gap: 32px; padding: 20px 24px 24px; }
  header { padding: 20px 24px 0; }
  section.notice, section.scale, section.app { margin: 20px 24px 0; }
  .column { display: flex; flex-direction: column; gap: 28px; flex: 1 1 0; min-width: 0; }
  .column + .column { flex-grow: 1.35; }
  section { order: 0 !important; }
}

button, input, select { font: inherit; color: inherit; }
button { cursor: pointer; border: 0; background: none; padding: 0; }
button:disabled { cursor: default; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip {
  display: inline-flex; align-items: center; gap: 8px; min-height: 36px; padding: 6px 14px;
  border-radius: 18px; border: 1px solid var(--line); text-align: start; overflow-wrap: anywhere;
}
.chip .icon { width: 18px; height: 18px; margin-inline-start: -4px; }
.chip.add { border-style: dashed; color: var(--soft); }
.chip[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: var(--on-accent); }
@media (hover: hover) {
  .chip:not([aria-pressed="true"]):not(:disabled):hover, .round:not(:disabled):hover, .quiet:hover, .outline:hover, .row:hover {
    background: color-mix(in srgb, var(--ink) 6%, transparent);
  }
}
.bean {
  width: 12px; height: 16px; border-radius: 50%; transform: rotate(25deg); flex: none;
  border: 1.5px solid var(--soft);
}
.bean.light { background: var(--bean-light); border-color: var(--bean-light); }
.bean.medium { background: var(--bean-medium); border-color: var(--bean-medium); }
.bean.dark { background: var(--bean-dark); border-color: var(--bean-dark); }
[aria-pressed="true"] .bean { border-color: var(--on-accent); }

.mill { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 16px; }
.mill .facts { display: flex; align-items: center; gap: 4px; min-width: 0; }
.mill select { max-width: 180px; height: 36px; margin-inline-end: 4px; color: var(--ink); }
.stepper { display: flex; align-items: center; gap: 6px; }
.stepper label { color: var(--soft); margin-inline-end: 4px; }
.round { display: grid; place-items: center; width: 36px; height: 36px; border-radius: 50%; }
.stepper .round { border: 1px solid var(--line); }
.round:disabled { opacity: .4; }
.stepper input { width: 64px; text-align: center; font-size: 18px; font-weight: 600; appearance: textfield; -moz-appearance: textfield; }
input::-webkit-inner-spin-button, input::-webkit-outer-spin-button { appearance: none; margin: 0; }
input, select, textarea {
  height: 40px; padding: 0 10px; border: 1px solid var(--line); border-radius: 10px; background: transparent;
}
textarea { font: inherit; color: inherit; height: auto; min-height: 64px; padding: 8px 10px; resize: vertical; }
select option { color: var(--ink); background: var(--surface); }
.editor { display: flex; flex-direction: column; gap: 10px; }
.editor label { color: var(--soft); }
.actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.actions select { max-width: 100%; height: 36px; }
.primary, .quiet, .danger, .outline { min-height: 36px; padding: 6px 14px; border-radius: 10px; font-weight: 500; }
.primary { background: var(--accent); color: var(--on-accent); }
.quiet { color: var(--soft); }
.outline { border: 1px solid var(--line); }
.link { color: var(--accent); text-decoration: underline; }
.hint {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 12px;
  padding: 12px; border: 1px solid var(--line); border-radius: 12px;
}
.assignment {
  display: grid; gap: 10px; padding: 14px; border-radius: 12px;
  background: color-mix(in srgb, var(--accent) 7%, var(--surface));
}
.assignment .chips { max-height: 180px; overflow-y: auto; padding: 3px; }
.assignment .primary, .facts, .saved, .when { overflow-wrap: anywhere; }
.pending { color: var(--accent); }
.saved { display: flex; gap: 8px; }
.editor [role="alert"] { color: var(--danger); }
.history .segments { flex-wrap: wrap; }
.history li { display: flex; align-items: center; border-bottom: 1px solid var(--line); }
.history .round { color: var(--soft); flex: none; }
.history .round:hover { color: var(--warning); }
.saved .icon, .row .icon { fill: var(--warning); }
.note { white-space: pre-line; overflow-wrap: anywhere; }
.row .icon { width: 16px; height: 16px; margin-inline-end: 4px; vertical-align: -3px; }
.row strong { font-weight: 600; }
.danger { background: var(--danger); color: #fff; }
.segments { display: flex; border: 1px solid var(--line); border-radius: 10px; padding: 3px; gap: 2px; }
.segments button { flex: 1 1 auto; min-height: 32px; padding: 4px 10px; border-radius: 7px; color: var(--soft); }
.segments button[aria-pressed="true"] {
  background: color-mix(in srgb, var(--ink) 10%, transparent); color: var(--ink); font-weight: 500;
}

.title { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; }
.title h3 { color: var(--ink); font-size: 16px; font-weight: 600; }
.title .quiet, .title .segments { margin-inline-start: auto; }
.tiles { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
.tiles dt { color: var(--soft); }
.tiles dd { font-size: 20px; font-weight: 600; line-height: 1.3; white-space: nowrap; }
.tiles .reference { font-size: 12px; font-weight: 400; color: var(--soft); white-space: normal; }
@container (max-width: 420px) { .tiles { grid-template-columns: repeat(2, 1fr); } }

.chart { min-width: 0; }
.chart.loading { height: 466px; }
.chart .temperature { fill: none; stroke: var(--bean-light); stroke-width: 1.6; }
.chart svg { display: block; max-width: 100%; touch-action: pan-y; border-radius: 6px; }
.legend { display: flex; flex-wrap: wrap; align-items: center; gap: 0 18px; color: var(--soft); margin-bottom: 6px; }
.key { display: flex; align-items: center; gap: 8px; }
.key::before { content: ""; width: 18px; height: 2px; background: var(--series); flex: none; }
.key.good::before { background: var(--soft); opacity: .6; }
.chart text { font-size: 12px; fill: var(--soft); }
.chart .name { fill: var(--ink); font-weight: 500; font-size: 13px; }
.chart .readout { text-anchor: end; font-variant-numeric: tabular-nums; }
.reading .readout { fill: var(--ink); }
.chart .end { text-anchor: end; } .chart .middle { text-anchor: middle; }
.chart .tick { font-variant-numeric: tabular-nums; }
.grid { stroke: var(--line); } .axis { stroke: var(--soft); opacity: .5; }
.range { fill: var(--good); opacity: .1; }
.target { stroke: var(--soft); stroke-width: 1.5; stroke-dasharray: 6 4; }
polyline { fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
polyline.this { stroke: var(--series); }
polyline.good { stroke: var(--soft); opacity: .6; }
.dot { fill: var(--series); stroke: var(--surface); stroke-width: 2; visibility: hidden; }
.cursor { stroke: var(--soft); visibility: hidden; }
.reading .dot, .reading .cursor, .live .dot { visibility: visible; }
details summary { cursor: pointer; color: var(--soft); min-height: 28px; }
details { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
th { font-weight: 500; color: var(--soft); overflow-wrap: anywhere; }
th, td { text-align: end; padding: 4px 6px; border-bottom: 1px solid var(--line); }
@container (max-width: 420px) { th, td { padding-inline: 3px; font-size: 13px; } }

.headline { font-size: 20px; font-weight: 600; line-height: 1.3; text-wrap: balance; }
ul { list-style: none; }
.row {
  display: grid; grid-template-columns: 1fr auto; gap: 0 12px; width: 100%; padding: 10px 8px; text-align: start;
  min-width: 0;
}
.row .main { overflow-wrap: anywhere; }
.row .facts { grid-column: 1 / -1; font-size: 13px; }
.row[aria-current] { background: color-mix(in srgb, var(--accent) 12%, transparent); }
.taste { color: var(--soft); }
.taste.good { color: var(--ink); }
.taste.good::before { content: "✓ "; }
`;

const PANEL_STYLE = `
:host { display: block; min-height: 100%; background: var(--primary-background-color); }
.bar {
  position: sticky; top: 0; z-index: 1; display: flex; align-items: center; gap: 12px;
  height: var(--header-height, 56px); padding: 0 16px; font-size: 20px;
  background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, #fff);
}
.menu { display: none; width: 40px; height: 40px; margin-inline-start: -8px; border: 0; background: none; color: inherit; cursor: pointer; }
.menu .icon { width: 24px; height: 24px; fill: currentColor; }
:host([narrow]) .menu { display: grid; place-items: center; }
main { max-width: 1160px; margin: 0 auto; padding: 24px; }
:host([narrow]) main { padding: 8px; }
`;

if (!customElements.get("roxy-barista-card")) {
  customElements.define("roxy-barista-card", RoxyBaristaCard);
  customElements.define("roxy-barista-panel", RoxyBaristaPanel);
  window.customCards = window.customCards ?? [];
  window.customCards.push({
    type: "roxy-barista-card",
    name: "Roxy Barista",
    description: "Bezugskurve, Bewertung, Rat, Bohnen, Mühlen und Verlauf / Shot curve, rating, advice, beans, grinders and history",
    preview: true,
    documentationURL: "https://github.com/SebasJPS/Roxy-listening-App",
  });
}
