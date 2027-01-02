/**
 * Barista-Karte der Roxy: Kurve, Bewertung, Rat, Bohnen, Mühlen und Verlauf.
 *
 * Reines JavaScript ohne Bibliotheken und ohne Build. Daten kommen über das Abo „roxy/subscribe“
 * (siehe websocket.py); alle Texte des Barista liefert die Integration fertig formuliert.
 */

const TEXTS = {
  de: {
    shot: "Bezug",
    pair: "Bohne & Profil",
    connections: "Verbindungen",
    recent: "Zuletzt verwendet",
    alternative: "Alternativen mit einem Tipp",
    prepareNext: "Für nächsten Bezug wählen",
    cancelNext: "Vorauswahl aufheben",
    assigned: "Zugeordnet",
    undo: "Rückgängig",
    allChoices: "Weitere Kombinationen",
    tasteMore: "Mehr",
    less: "Weniger",
    ask: "Wie schmeckt’s?",
    curveMode: "Kurven anordnen",
    pairMode: "Geteilt",
    allMode: "Gemeinsam",
    axis: "Skala links",
    goal: "Soll",
    weight: "Gewicht",
    temperature: "Temperatur",
    avgTemp: "Ø Temp.",
    avgPressure: "Druck der Hauptstufe",
    compare: "Vorlage einblenden",
    goalWeight: "Zielgewicht",
    emptyHistory: "Noch keine Bezüge im Verlauf.",
    nameAndNote: "Name & Notiz",
    liveHint: "Während des Bezugs siehst du die Livekurven.",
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
    meanTemp: "Mittlere Brühtemperatur der Hauptstufe",
    noTemp: "Für diesen Bezug fehlen Temperaturmesswerte.",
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
    shot: "Shot",
    pair: "Beans & profile",
    connections: "Connections",
    recent: "Last used",
    alternative: "Or assign in one tap",
    prepareNext: "Select for next shot",
    cancelNext: "Clear selection",
    assigned: "Assigned",
    undo: "Undo",
    allChoices: "More combinations",
    tasteMore: "More",
    less: "Less",
    ask: "How did it taste?",
    curveMode: "Chart layout",
    pairMode: "Split",
    allMode: "Together",
    axis: "Left axis",
    goal: "Target",
    weight: "Weight",
    temperature: "Temperature",
    avgTemp: "Avg. temp.",
    avgPressure: "Main stage pressure",
    compare: "Show reference",
    goalWeight: "Target weight",
    emptyHistory: "No shots in your history yet.",
    nameAndNote: "Name & note",
    liveHint: "The live chart is shown while brewing.",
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
    meanTemp: "Mean brew temperature during the main stage",
    noTemp: "No temperature readings for this shot.",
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
  more: "M5 12h.2M12 12h.2M19 12h.2M4.6 12a.6.6 0 1 0 1.2 0 .6.6 0 1 0-1.2 0M11.5 12a.6.6 0 1 0 1.2 0 .6.6 0 1 0-1.2 0M18.5 12a.6.6 0 1 0 1.2 0 .6.6 0 1 0-1.2 0",
  lemon: "M3 17Q2 7 14 4q.8-3 4-1 4 1 3 4-1 1-1 2-2 10-12 11-2 3-5 0-2-2 0-3Zm4-4q1-3 4-4",
  heart: "M12 21 3.5 12C-2 6 6.5-1 12 6.7 17.5-1 26 6 20.5 12Z",
  tick: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0m-15 0 3 3 7-7",
  back: "M9 5 3 11l6 6M3 11h12a5 5 0 0 1 0 10h-2",
  ok: "m4 12 5 5L20 6",
  star: "m12 2.1 3.1 6.4 7 1-5.1 5 .9 7-5.9-3.3-6.2 3.3 1.1-7-5-5 7-1z",
  scale: "M6 4h12l3 16H3L6 4zM8 9q4-3 8 0l-2 4h-4zM12 13l1-3",
  adjust: "M3 7h4m4 0h10M3 17h10m4 0h4M7 7a2 2 0 1 0 4 0 2 2 0 1 0-4 0M13 17a2 2 0 1 0 4 0 2 2 0 1 0-4 0",
  chev: "m9 6 6 6-6 6",
  bean: "M19.2 4.7C15.6 1.1 9.6 2.9 5.7 7.3S1 17.1 4.8 20s9.3 1 13.1-3.1S22.7 8.3 19.2 4.7ZM4.8 19.8C7.2 14 11 15 12 12s-.3-5.8 6.7-7.7",
  clock: "M3 11a9 9 0 1 1 2.4 7.3M3 5v6h6M12 7v5l3 2",
  wave: "M2 13h5l3-10 4 18 3-10 1.5 2H22",
  cup: "M2.5 9h15v3a7 7 0 0 1-7 7h-1a7 7 0 0 1-7-7zM18 10h1a3 3 0 0 1 0 6h-2.7M2 21.5h17M8 6c-2-2 2-2 0-4M13 6c-2-2 2-2 0-4",
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
  minus: "M19,13H5V11H19V13Z",
  edit: "M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.93L14.06,6.18L3,17.25Z",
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
  const node = svg("svg", { viewBox: "0 0 24 24", "aria-hidden": "true", class: ["menu", "edit", "plus", "minus", "info"].includes(name) ? "icon" : "icon stroke" });
  node.append(svg("path", { d: ICONS[name] }));
  return node;
}

/** Je Paar liegen die Teilstriche beider Skalen auf denselben Höhen. */
function chartScales(curve, reference, target, live, width) {
  const values = (key) => [...(curve[key] ?? []), ...(reference?.[key] ?? [])];
  const extent = (key, minimum) => Math.max(minimum, ...values(key));
  const longest = Math.max(live ? 30 : 10, curve.time_s.at(-1) ?? 0, reference?.time_s?.at(-1) ?? 0);
  const spacing = Math.max(2, Math.floor((width - 56) / 53));
  const interval = [5, 10, 15, 20, 30, 60, 120, 300].find((s) => Math.ceil(longest / s) <= spacing)
    ?? Math.ceil(longest / spacing);
  const end = interval * Math.ceil(longest / interval);
  const series = {};
  const ticks = 4;
  if (curve.temp?.length && curve.temp.length === curve.time_s.length) {
    const { bottom, top, step } = temperatureScale(curve, reference);
    series.temp = { low: bottom, high: top, ticks: Math.round((top - bottom) / step) };
  }
  const weight = Math.max(extent("weight", target || 0), 40);
  const divisions = series.temp?.ticks ?? ticks;
  series.weight = { low: 0, high: niceStep(weight / divisions) * divisions, ticks: divisions };
  series.pressure = { low: 0, high: niceStep(extent("pressure", 9) / 2) * 2, ticks: 2 };
  series.flow = { low: 0, high: niceStep(extent("flow", 2) / 2) * 2, ticks: 2 };
  return { series, end, interval };
}

function niceStep(minimum) {
  const magnitude = 10 ** Math.floor(Math.log10(Math.max(1, minimum)));
  return magnitude * [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((n) => magnitude * n >= minimum);
}

function marker(key, x, y, r) {
  const g = svg("g", { transform: `translate(${x} ${y})`, class: `mark ${key}` });
  const a = r + 1;
  if (key === "pressure") g.append(svg("path", { d: `M0 -${a}L${a} ${r}H-${a}Z` }));
  else if (key === "flow") g.append(svg("path", { d: `M0 -${a}L${a} 0 0 ${a} -${a} 0Z` }));
  else if (key === "weight") g.append(svg("rect", { x: -r, y: -r, width: r * 2, height: r * 2, rx: 1 }));
  else g.append(svg("circle", { r }));
  return g;
}

/** Kaffeekirschen für die Rezeptkarte. Alle Formen sind fest vorgegeben. */
function coffeeBranch() {
  const leaf = (x, y, angle, scale, color) => {
    const veins = Array.from({ length: 7 }, (_, i) => {
      const px = 6 + i * 8;
      const py = i < 3 ? -1 : 0;
      const len = Math.sin((i + 1) * Math.PI / 8) * 9 + 3;
      return `<path stroke-width=".66" d="M${px} ${py}q6-1 12 ${-len}M${px+2} ${py}q3 0 12 ${len}"/>`;
    });
    return `<g transform="translate(${x} ${y}) rotate(${angle}) scale(${scale})" fill="${color}">
      <path d="M0 0 C8-2 8-11 20-12 Q36-17 52-9 Q60-4 79-2 C67 0 65 9 55 10 Q44 18 28 14 Q13 14 0 0" stroke="${color}"/>
      <g fill="none" stroke="#f8ecce" opacity=".8" stroke-linecap="round">
      <path d="M-1 0Q24-3 38 0T77-2" stroke-width="1.15"/>${veins.join("")}</g></g>`;
  };
  const fruit = (x, y, r, angle, color) => `<g transform="translate(${x} ${y}) rotate(${angle}) scale(${r/9})">
    <ellipse rx="9" ry="11" fill="${color}" stroke="#f1dbc0" stroke-width=".6"/>
    <path d="M-6 1 Q-6-4-3-6" fill="none" stroke="#ffe0ab" stroke-width="1.4" stroke-linecap="round"/>
    <path d="M-6 7Q5 6 8-4Q10 10-2 11" fill="#642a1c" opacity=".33"/>
    <path d="m-2 9 4-2 -2 4" stroke="#643723" stroke-width="1.5"/></g>`;
  return encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 156">
    <path d="M162-15Q133 30 88 60T29 130M88 61Q60 37 22 47M92 57Q112 90 104 126M119 31Q87 12 48 10" stroke="#826248" stroke-width="3" fill="none"/>
    ${leaf(117,31,190,1.1,'#57705a')}${leaf(127,26,-100,1,'#304b40')}${leaf(124,29,69,1.23,'#415947')}
    ${leaf(89,60,-166,.98,'#3b5848')}${leaf(97,55,50,1,'#778462')}${leaf(78,68,118,1.1,'#405845')}
    ${leaf(72,74,158,.90,'#788461')}${leaf(90,64,78,1.09,'#274c40')}
    ${fruit(109,49,10,-16,'#a13e25')}${fruit(119,57,9,-20,'#cf622f')}${fruit(97,62,11,14,'#be4d2a')}
    ${fruit(111,73,11,-18,'#913c24')}${fruit(79,50,9,24,'#df8040')}${fruit(77,67,10,12,'#b33f25')}
    ${fruit(62,60,8,7,'#863726')}${fruit(88,78,10,-8,'#d56435')}</svg>`);
}


/** Auch der Anstieg um wenige Grad soll auf der Temperaturskala erkennbar sein. */
function temperatureScale(curve, reference) {
  const values = [...curve.temp, ...(curve.temp_target ?? []), ...(reference?.temp ?? [])];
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
    this._page = "shot";
    this._combined = false;
    this._axis = "temp";
    this._compare = false;
    this._settings = false;
    this._moreTastes = false;
    this._expanded = null;
    this._cursor = null;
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
    if (event.reset) {
      this._cursor = null;
      if (!this._shotDraft && !this._draft && !this._profileDraft && !this._millDraft) {
        this._page = "shot";
        if (this.hasAttribute("panel")) this._scrollTop();
      }
      this._renderSoon();
    } else if (!this._shotDraft) {
      // Nach dem Ablesen wieder den neuesten Messpunkt zeigen.
      this._cursor = null;
      if (this._pressed) this._waiting = true;
      else this._renderShot();
    }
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
    if (moved || other) {
      this._cursor = null;
      this._moreTastes = false;
      this._follow();
    }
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
    const newest = this._barista?.shots[0];
    if (!this._selected && newest && !newest.confirmed) return newest;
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
      ["header", "nav", "notice", "scale", "scaleDetails", "app", "beans", "choice", "advice", "rate", "shot", "history"].map(
        (name) => [name, el(name === "nav" ? "nav" : "section", { class: name })]),
    );
    const { header, nav, notice, scale, app, beans, choice, advice, rate, shot, history } = this._sections;
    this.shadowRoot.addEventListener("pointerdown", (event) => {
      clearTimeout(this._releasing);
      this._pressed = Boolean(event.target.closest("button, select"));
    });
    this._menu = this._button("Menu", () => this.dispatchEvent(
      new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }),
    ), { class: "round menu" }, icon("menu"));
    this._settingsButton = this._button("Connections", () => {
      this._settings = !this._settings;
      this._renderNav();
    }, { class: "round settings" }, icon("adjust"));
    this._card = el("ha-card", {},
      el("div", { class: "layout" },
        el("div", { class: "brand" }, this._menu, icon("cup"), el("h2", {}, "Roxy")),
        nav,
        el("div", { class: "controls" }, header, scale, this._settingsButton),
        el("div", { class: "content" },
          notice, app, this._sections.scaleDetails,
          el("div", { class: "body" },
            el("div", { class: "instrument" }, shot, advice),
            el("div", { class: "side" }, choice, rate),
          ),
          beans, history,
        ),
      ),
    );
    this.shadowRoot.append(style, this._card);
  }

  _scrollTop() {
    if (this._card.getBoundingClientRect().top < 0) this._card.scrollIntoView({ block: "start" });
  }

  _navigate(page) {
    this._page = page;
    this._settings = false;
    this._render();
    this._scrollTop();
  }

  _renderNav() {
    this._card.dataset.page = this._page;
    this._card.classList.toggle("settings-open", this._settings);
    this._menu.setAttribute("aria-label", this._t.menu);
    this._settingsButton.setAttribute("aria-label", this._t.connections);
    this._settingsButton.title = this._t.connections;
    this._settingsButton.setAttribute("aria-expanded", String(this._settings));
    const key = [this._language, this._page].join("-");
    if (key === this._navKey) return;
    this._navKey = key;
    this._swap("nav", [["shot", "wave"], ["beans", "bean"], ["history", "clock"]].map(([page, symbol]) =>
      this._button(this._t[page], () => this._navigate(page), {
        key: `page-${page}`, "aria-current": this._page === page ? "page" : undefined,
      }, icon(symbol), this._t[page]),
    ));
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
    this._renderNav();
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
    this._swap("header", machine && el("span", { class: `status ${state}`, role: "status" }, label));
    this._card.classList.toggle("released", !!machine?.paused);
  }

  /** Was die Waage gerade anzeigt. Ist sie aus, bleibt die Zeile weg. */
  _renderScale() {
    const scale = this._scale;
    this._card.classList.toggle("retrying", Boolean(scale?.retrying && !this._machine?.paused));
    if (scale?.retrying && !this._machine?.paused) {
      this._swap("scale");
      this._swap("scaleDetails", icon("scale"), this._t.retryScale);
      return;
    }
    if (!scale?.connected) {
      this._swap("scaleDetails");
      this._swap("scale");
      return;
    }
    const time = scale.timer && `${Math.floor(scale.timer / 60)}:${String(Math.floor(scale.timer % 60)).padStart(2, "0")}`;
    const facts = [
      scale.flow !== null && `${this._number(scale.flow)} g/s`,
      time,
      scale.battery !== null && `${this._t.battery} ${scale.battery} %`,
    ];
    this._swap("scaleDetails", icon("scale"), [this._t.scale, ...facts].filter(Boolean).join(" · "));
    this._swap(
      "scale",
      icon("scale"),
      el("strong", {}, scale.weight === null ? "–" : `${this._number(scale.weight)} g`),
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
    const barista = this._barista;
    if (!barista) {
      this._card.classList.remove("has-compact");
      this._swap("shot", el("p", { class: "empty" }, this._t.notReady));
      this._swap("choice");
      return;
    }
    if (this._live && !this._shotDraft) {
      this._card.classList.remove("has-compact");
      this._renderLive();
      return;
    }

    const shot = this._shot;
    const assign = barista.may_change && !this._shotDraft && shot && !shot.confirmed;
    this._swap("choice", this._recipe(shot, assign), this._misplaced());
    const notes = [
      this._machine?.paused && el("p", { class: "facts" }, this._t.notRecording),
      barista.prepared && el("p", { class: "prepared" }, icon("tick"), `${this._t.next} · ${this._currentName}`),
    ];
    if (!shot) {
      this._card.classList.remove("has-compact");
      const any = barista.shots.length > 0;
      this._swap("shot", ...notes,
        el("p", { class: "empty" }, any ? this._t.noShotWith(this._currentName) : this._t.noShot));
      return;
    }

    const latest = shot === this._latest;
    const newest = shot === barista.shots[0];
    const good = this._reference(shot.beans, shot.profile, shot.grinder, shot.id);
    const curve = this._detail(shot)?.curve;
    const title = newest ? this._t.lastShot : latest ? this._t.lastShotWith : this._t.earlierShot;
    const save = shot.saved ? this._t.saved : this._t.save;
    const smallAssignment = !this._shotDraft && barista.may_change && (assign || barista.undoable === shot.id);
    this._card.classList.toggle("has-compact", Boolean(smallAssignment));
    this._swap("shot",
      ...notes,
      el("div", { class: "split heading" },
        el("div", {},
          el("h3", {}, title),
          el("p", { class: "when" }, this._when(shot.at),
            !smallAssignment && ` · ${this._combination(shot.beans, shot.profile)}`)),
        barista.may_change && !this._shotDraft && this._button(save,
          () => this._do("shot/update", { shot: shot.id, saved: !shot.saved }), {
            class: "outline star", key: `star-${shot.id}`, "aria-label": this._t.saveShot,
            "aria-pressed": String(shot.saved), title: save,
          }, icon("star"), el("span", {}, save)),
      ),
      this._selected && !this._shotDraft && this._button(this._t.backTo(this._currentName),
        () => this._select(null), { class: "quiet", key: "back" }),
      shot.saved && (shot.note || shot.name) && !this._shotDraft && this._savedAs(shot),
      !shot.complete && el("p", { class: "facts" }, this._t.incomplete),
      this._tiles(
        [this._t.time, shot.duration, "s", good?.duration],
        [this._t.cup, shot.weight, "g", good?.weight],
        [this._t.pressure, shot.pressure, "bar", good?.pressure, this._t.avgPressure],
        [this._t.avgTemp, shot.brew_temp, "°C", good?.brew_temp, this._t.meanTemp],
      ),
      smallAssignment && this._recipe(shot, assign, true),
      curve
        ? this._chart({ curve, target: shot.target, range: shot.good_range, good })
        : el("div", { class: "chart loading" }),
      this._shotFacts(shot),
      curve && this._table(curve),
      barista.may_change && (this._shotDraft?.id === shot.id ? this._shotEditor(shot) : this._shotActions(shot)),
    );
  }

  _shotFacts(shot) {
    const facts = [
      this._grinderName(shot.grinder),
      shot.grind !== null && `${this._t.grind} ${this._number(shot.grind, 2)}`,
      `${this._t.dose} ${this._number(shot.dose)} g`,
      `1:${this._number(shot.ratio)}`,
      this._climate(shot.room) && `${this._t.room}: ${this._climate(shot.room)}`,
    ];
    return el("p", { class: "facts recipe-facts" }, facts.filter(Boolean).join(" · "));
  }

  _renderLive() {
    const { curve, target, beans, profile, grinder } = this._live;
    const last = (key) => curve[key].at(-1);
    const good = this._reference(beans, profile, grinder);
    const weight = last("weight");
    this._swap("choice",
      el("div", { class: "goal" },
        el("h3", {}, this._t.goalWeight),
        el("p", {}, this._measure(weight, "g"), target > 0 && ` / ${this._number(target)} g`),
        target > 0 && el("progress", { value: weight ?? 0, max: target, "aria-label": this._t.goalWeight }),
      ),
      this._recipe(null, false),
    );
    this._swap("shot",
      el("div", { class: "heading" },
        el("h3", {}, this._t.brewing),
        el("p", { class: "when" }, this._combination(beans, profile))),
      el("div", { class: "live" },
        this._tiles(
          [this._t.time, last("time_s"), "s", good?.duration],
          [this._t.cup, weight, "g", good?.weight],
        ),
        el("div", { class: "instant" },
          el("span", {}, this._t.pressure, " ", this._measure(last("pressure"), "bar")),
          el("span", {}, this._t.flow, " ", this._measure(last("flow"), "ml/s")),
          el("span", {}, this._t.temperature, " ", this._measure(last("temp"), "°C")),
        ),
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

  _measure(value, unit) {
    return el("span", { class: "measure" },
      Number.isFinite(value) ? this._number(value) : "–", el("small", {}, ` ${unit}`));
  }

  _tiles(...tiles) {
    return el("dl", { class: "tiles" },
      tiles.map(([label, value, unit, reference, title]) =>
        el("div", { title },
          el("dt", {}, label),
          el("dd", {}, this._measure(value, unit)),
          this._compare && reference != null &&
            el("dd", { class: "reference" }, `${this._t.template} ${this._number(reference)}`),
        ),
      ),
    );
  }

  /** Gleiche Kombinationen zusammenfassen, die zuletzt benutzten zuerst. */
  _alternatives(beans, profile) {
    const pairs = new Map();
    for (const b of this._barista.beans) {
      for (const p of b.profiles) {
        if (b.id !== beans || p.id !== profile) pairs.set(`${b.id}/${p.id}`, [b, p]);
      }
    }
    const list = [];
    for (const s of this._barista.shots) {
      const key = `${s.beans}/${s.profile}`;
      if (s.confirmed && pairs.has(key)) {
        list.push(pairs.get(key));
        pairs.delete(key);
      }
    }
    return [...list, ...pairs.values()];
  }

  _recipe(shot, assign, compact = false) {
    const barista = this._barista;
    const live = Boolean(this._live && !this._shotDraft);
    const undo = shot && barista.undoable === shot.id && barista.may_change;
    const chosen = assign || undo || this._selected || (!barista.prepared && shot);
    const b = chosen && shot ? this._beans(shot.beans) : this._current;
    const p = b.profiles.find((item) => item.id === (chosen && shot ? shot.profile : b.selected));
    const dose = chosen && shot ? shot.dose : p.dose_g ?? barista.default_dose;
    const grind = chosen && shot ? shot.grind : barista.grind;
    const label = assign ? this._t.pair : undo ? this._t.assigned :
      chosen && shot ? this._t.onThisShot : barista.prepared ? this._t.prepared : this._t.recent;
    const choose = (beans, profile) => assign
      ? this._do("shot/assign", { shot: shot.id, beans, profile })
      : this._do("beans/select", { beans, profile });
    const main = assign ? this._t.confirm : this._t.prepareNext;
    const group = assign ? shot.id : "next";
    const pairs = !live && !undo && !this._shotDraft && barista.may_change && (assign || !this._selected)
      ? this._alternatives(b.id, p.id) : [];
    const expanded = group === this._expanded;
    const key = `${compact ? "short" : "full"}-${group}`;
    const action = !barista.may_change || this._shotDraft || live || (!assign && !undo && this._selected) ? null :
      undo ? this._button(this._t.undo, () => this._do("shot/undo", { shot: shot.id }),
        { class: "quiet", key: `undo-${key}` }, icon("back"), this._t.undo) :
      !assign && barista.prepared ? this._button(this._t.cancelNext, () => this._do("shot/repeat", { shot: null }),
        { class: "quiet", key: "clear-next" }, icon("back"), this._t.cancelNext) :
      this._button(main, () => choose(b.id, p.id), {
        class: "primary", key: `confirm-${key}`, "aria-label": `${main} · ${b.name} · ${p.name}`,
      }, icon("ok"), main);
    return el("div", { class: compact ? "recipe compact" : "recipe full" },
      el("div", { class: "intro" },
        el("div", { class: "summary" },
          !compact && el("div", { class: "eyebrow" }, icon(undo ? "tick" : "bean"), label),
          el("h3", {}, b.name),
          el("p", { class: "blend" }, el("strong", {}, p.name), ` · ${this._t.dose} ${this._number(dose)} g`),
          !compact && grind != null && el("p", { class: "facts" }, `${this._t.grind} ${this._number(grind, 2)}`),
        ),
        action,
      ),
      pairs.length > 0 && !compact && el("p", { class: "alternatives" }, assign ? this._t.alternative : this._t.allChoices),
      pairs.length > 0 && el("div", { class: "pairs" },
        pairs.slice(0, expanded ? pairs.length : 2).map(([bean, profile]) =>
          this._button(`${bean.name} · ${profile.name}`, () => choose(bean.id, profile.id),
            { class: "pair", key: `${key}-${bean.id}-${profile.id}`, "aria-label": `${bean.name} · ${profile.name}` },
            !compact && icon("bean"), el("span", {}, bean.name, el("em", {}, profile.name)),
            !compact && icon(assign ? "ok" : "chev")))),
      pairs.length > 2 && this._button(expanded ? this._t.less : this._t.more, () => {
        this._expanded = expanded ? null : group;
        this._renderShot();
      }, { class: "quiet", key: `expand-${key}`, "aria-expanded": String(expanded) }),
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
      this._render();
      this._sections.shot.querySelector(keep ? "#shot-name" : "form select, form input")?.focus();
    };
    return el(
      "div",
      { class: "actions" },
      this._button(shot.saved ? this._t.editShot : this._t.nameAndNote, () => edit(true), {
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
          [time, curve.pressure[i], curve.flow[i], curve.weight[i], curve.temp?.[i]].map((value) =>
            el("td", {}, value?.toLocaleString(this._language, { minimumFractionDigits: 1, maximumFractionDigits: 1 }) ?? "–"),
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

  /** Eine Zeitachse für alle Reihen. Die Skalen gelten auch beim Umschalten. */
  _chart({ curve, target, range, good, live = false }) {
    const t = this._t;
    const compare = this._compare && Boolean(good);
    const reference = compare ? this._detail(good)?.curve : null;
    const width = Math.max(this._width, 210);
    const { series, end, interval } = chartScales(curve, reference, target, live, width);
    const keys = Object.keys(series);
    const axis = series[this._axis] ? this._axis : keys[0];
    const together = this._combined;
    const labels = { temp: t.temperature, weight: t.weight, pressure: t.pressure, flow: t.flow };
    const time = el("span", { class: "stamp" });
    const setPoint = el("span", { class: "setpoint" });
    const changeAxis = (key) => {
      this._axis = key;
      this._renderShot();
    };
    const toolbar = el("div", { class: "plotbar" },
      this._segments(t.curveMode, [[false, t.pairMode], [true, t.allMode]], together, (mode) => {
        this._combined = mode;
        this._renderShot();
      }),
      setPoint, time);
    const chart = el("div", { class: `chart${together ? " combined" : ""}` }, toolbar,
      !series.temp && el("p", { class: "facts" }, t.noTemp));
    const groups = [["temp", "weight"], ["pressure", "flow"]].map((pair) => pair.filter((k) => series[k]));
    const readouts = {};
    const unit = { temp: "°C", weight: "g", pressure: "bar", flow: "ml/s" };
    const legend = (key) => {
      const symbol = svg("svg", { width: 12, height: 12, "aria-hidden": "true" });
      symbol.append(marker(key, 6, 6, 5));
      const value = readouts[key] = el("strong");
      const content = [symbol, el("span", {}, labels[key]), value];
      const cls = `legend ${key}`;
      return together ? this._button(labels[key], () => changeAxis(key), {
        class: cls, key: `axis-${key}`, "aria-pressed": String(axis === key),
      }, ...content) : el("span", { class: cls }, content);
    };
    const left = width < 450 ? 28 : 34;
    const right = width - (together ? 18 : left);
    const x = (seconds) => left + seconds / end * (right - left);
    const cursors = [];
    const dots = {};
    const plots = [];
    const show = (at) => {
      this._cursor = at;
      const i = at == null ? curve.time_s.length - 1 : nearest(curve.time_s, at);
      const seconds = curve.time_s[i];
      if (seconds == null) return;
      time.textContent = `${this._number(seconds)} s`;
      const goal = curve.temp_target?.[i];
      setPoint.hidden = !series.temp || goal == null;
      if (!setPoint.hidden) setPoint.textContent = `${t.goal} ${this._number(goal)} °C`;
      for (const cursor of cursors) {
        cursor.setAttribute("visibility", at == null ? "hidden" : "visible");
        cursor.setAttribute("transform", `translate(${x(seconds)} 0)`);
      }
      for (const key of keys) {
        const value = curve[key][i];
        const label = `${this._number(value)} ${unit[key]}`;
        readouts[key].textContent = label;
        dots[key].setAttribute("transform", `translate(${x(seconds)} ${series[key].y(value)})`);
        const ref = reference?.[key];
        const comparable = ref?.length && seconds <= reference.time_s.at(-1);
        if (compare) {
          const refValue = comparable ? this._number(ref[nearest(reference.time_s, seconds)]) : "–";
          readouts[key].append(el("small", { class: "ref-value" }, ` ${t.template} ${refValue}`));
        }
      }
      for (const [root, plotted] of plots) {
        root.setAttribute("aria-label", [t.chart, time.textContent,
          ...plotted.map((key) => `${labels[key]} ${readouts[key].textContent}`)].join(" · "));
      }
    };
    const draw = (plotted, last) => {
      const tall = width >= 450;
      const height = together ? (tall ? 284 : 210) : (tall ? 140 : 118);
      const top = 10;
      const bottom = height - (last ? 25 : 10);
      const root = svg("svg", {
        viewBox: `0 0 ${width} ${height}`, width, height, class: "plot", role: "img", tabindex: 0,
        "data-key": `plot-${plotted[0]}`,
      });
      plots.push([root, plotted]);
      const grids = new Set();
      for (const key of plotted) {
        const s = series[key];
        s.y = (v) => bottom - (v - s.low) / (s.high - s.low) * (bottom - top);
        if (together && key !== axis) continue;
        const start = together || key === plotted[0];
        for (let i = 0; i <= s.ticks; i++) {
          const val = s.low + i * (s.high - s.low) / s.ticks;
          const y = s.y(val);
          if (!grids.has(Math.round(y))) {
            root.append(svg("line", { x1: left, x2: right, y1: y, y2: y, class: "grid" }));
            grids.add(Math.round(y));
          }
          root.append(svg("text", {
            x: start ? left - 6 : right + 6, y: y + 4, "text-anchor": start ? "end" : "start", class: key,
          }, this._number(val, 2)));
        }
      }
      for (let second = 0; second <= end; second += interval) {
        const pos = x(second);
        if (second && second < end) root.append(svg("line", {
          x1: pos, x2: pos, y1: top, y2: bottom, class: "grid vertical",
        }));
        if (last) root.append(svg("text", {
          x: pos, y: height - 4, "text-anchor": pos > width - 18 ? "end" : "middle",
        }, `${second} s`));
      }
      if (plotted.includes("temp") && curve.temp_target?.length) {
        const points = curve.temp_target.map((v, i) => {
          const y = series.temp.y(v);
          return i ? `H${x(curve.time_s[i])}V${y}` : `M${x(curve.time_s[0])},${y}`;
        });
        root.append(svg("path", { d: points.join(" "), class: "target temp" }));
      }
      if (plotted.includes("weight") && target > 0) {
        const y = series.weight.y(target);
        root.append(svg("line", { x1: left, x2: right, y1: y, y2: y, class: "target weight" }));
      }
      const line = (c, key, kind) => {
        const points = c.time_s.map((sec, i) =>
          `${x(sec).toFixed(1)},${series[key].y(c[key][i]).toFixed(1)}`);
        root.append(svg("polyline", { points: points.join(" "), class: `${kind} ${key}` }));
      };
      for (const key of plotted) {
        if (reference?.[key]?.length) line(reference, key, "reference");
      }
      for (const key of plotted) line(curve, key, key === axis && together ? "active" : "series");
      const cursor = svg("line", { y1: top, y2: bottom, class: "cursor" });
      cursors.push(cursor);
      root.append(cursor);
      for (const key of plotted) {
        dots[key] = marker(key, 0, 0, 4);
        root.append(dots[key]);
      }
      const follow = (event) => {
        const box = root.getBoundingClientRect();
        const pos = (event.clientX - box.left) * width / box.width;
        show(curve.time_s[nearest(curve.time_s, (pos - left) / (right - left) * end)]);
      };
      root.addEventListener("pointermove", follow);
      root.addEventListener("pointerdown", follow);
      root.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") show(null); });
      root.addEventListener("pointerup", () => { if (live) show(null); });
      root.addEventListener("pointercancel", () => show(null));
      root.addEventListener("blur", () => show(null));
      root.addEventListener("keydown", (event) => {
        if (event.key === "Escape") show(null);
        const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
        if (!move) return;
        event.preventDefault();
        const times = curve.time_s;
        const from = this._cursor != null ? nearest(times, this._cursor) : move > 0 ? -1 : times.length;
        show(times[Math.max(0, Math.min(times.length - 1, from + move))]);
      });
      chart.append(root);
    };
    for (const group of groups) {
      chart.append(el("div", { class: "keys" }, group.map(legend)));
      if (!together) draw(group, group === groups.at(-1));
    }
    if (together) {
      draw(keys, true);
      chart.append(el("label", { class: "picker" }, t.axis,
        el("select", { "data-key": "axis", onchange: (e) => changeAxis(e.target.value) },
          keys.map((key) => el("option", { value: key, selected: key === axis }, `${labels[key]} (${unit[key]})`)))));
    }
    const hints = el("div", { class: "hints" });
    if (target > 0) hints.append(el("span", { class: "weight setpoint" }, `${t.goal} ${this._number(target)} g`));
    if (range) hints.append(el("span", { class: range.measure },
      `${labels[range.measure]} · ${t.good} ${this._number(range.from)}–${this._number(range.to)} ${unit[range.measure]}`));
    if (good) hints.append(this._button(t.compare, () => {
      this._compare = !this._compare;
      this._renderShot();
    }, { class: "outline", key: "compare", "aria-pressed": String(compare) },
    icon("wave"), `${t.template} · ${this._when(good.at, true)}`));
    chart.append(hints);
    show(this._cursor);
    return chart;
  }


  // ------------------------------------------------------------------ Bewertung und Rat

  _renderRate() {
    const shot = this._shot;
    if (!shot || this._live || !this._barista.may_change || this._shotDraft) {
      this._swap("rate");
      return;
    }
    const rate = (taste, strength) => this._do("rate", { shot: shot.id, taste, strength });
    const open = this._moreTastes || TASTES.indexOf(shot.taste) > 2;
    this._swap("rate",
      el("h3", {}, this._t.ask),
      shot !== this._barista.shots[0] &&
        el("p", { class: "facts" }, `${this._when(shot.at)} · ${this._combination(shot.beans, shot.profile)}`),
      el("div", { class: "tastes" },
        TASTES.slice(0, open ? TASTES.length : 3).map((taste, i) =>
          this._button(this._taste(taste), () => rate(taste === shot.taste ? null : taste, "normal"), {
            class: "outline", key: `taste-${taste}`, "aria-pressed": String(taste === shot.taste),
          }, i < 3 && icon(["heart", "lemon", "bean"][i]), this._taste(taste))),
        TASTES.indexOf(shot.taste) <= 2 && this._button(this._t.tasteMore, () => {
          this._moreTastes = !open;
          this._renderRate();
        }, { class: "outline", key: "more-tastes", "aria-expanded": String(open) },
        icon("more"), open ? this._t.less : this._t.tasteMore),
      ),
      shot.taste && shot.taste !== "good" && [
        el("p", { class: "facts" }, this._t.howMuch),
        this._segments(this._t.howMuch,
          ["mild", "normal", "strong"].map((strength) => [strength, this._t[strength]]),
          shot.strength, (strength) => rate(shot.taste, strength)),
      ],
    );
  }


  _renderAdvice() {
    const shot = this._shot;
    if (!this._barista) {
      this._swap("advice");
      return;
    }
    if (this._live && !this._shotDraft) {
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
      this._navigate("shot");
      this._sections.shot.querySelector("form")?.scrollIntoView({ block: "nearest" });
      this.dispatchEvent(new CustomEvent("hass-notification", {
        detail: { message: this._t.finishEdit }, bubbles: true, composed: true,
      }));
      return;
    }
    this._page = "shot";
    this._cursor = null;
    this._moreTastes = false;
    this._selected = id;
    this._shotDraft = null;
    this._outdated = false;
    this._confirming = null;
    this._render();
    this._scrollTop();
  }

  _renderHistory() {
    const { shots = [], beans = [], current } = this._barista ?? {};
    if (!shots.length) {
      this._swap("history", el("h3", {}, this._t.history), el("p", { class: "empty" }, this._t.emptyHistory));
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
      this._live && el("p", { class: "facts" }, this._t.liveHint),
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

  _temperaturePreview(shot) {
    const values = shot.temp_preview;
    if (!values?.length) return null;
    const { bottom, top } = temperatureScale({ temp: values });
    const points = values.map((value, i) =>
      `${1 + (i * 70) / Math.max(1, values.length - 1)},${21 - ((value - bottom) / (top - bottom)) * 20}`);
    const graph = svg("svg", { width: 72, height: 22, "aria-hidden": "true" });
    graph.append(svg("polyline", { class: "heat", points: points.join(" ") }));
    return el("span", { class: "preview", title: this._t.meanTemp },
      graph, `${this._t.brewTemp} Ø ${this._number(shot.brew_temp)} °C`);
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
        { class: "row", disabled: !!this._live, key: `row-${shot.id}`, "aria-current": shot === this._shot ? "true" : undefined },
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
        this._temperaturePreview(shot),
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
    this._card = document.createElement("roxy-barista-card");
    this._card.setConfig({});
    this._card.setAttribute("panel", "");
    this.attachShadow({ mode: "open" }).append(style, this._card);
    this._update();
  }

  set hass(hass) {
    this._hass = hass;
    this._update();
  }

  set narrow(narrow) {
    this.toggleAttribute("narrow", Boolean(narrow));
    this._update();
  }

  _update() {
    if (!this._card || !this._hass) return;
    this._card.hass = this._hass;
    this._card.toggleAttribute("narrow", this.hasAttribute("narrow"));
  }
}

const STYLE = `
:host {
  display: block; min-width: 0;
  --ink: #252722; --soft: #62665f; --line: #e4e3dc; --surface: #fffefa; --muted: #f6f5f0;
  --bg: #f4f3ef; --accent: #a44220; --on-accent: white; --action: #a44220;
  --heat: #b7451e; --weight: #2c60bc; --pressure: #146e60; --flow: #8550aa;
  --good: #32734f; --wash: #edf4ec; --warning: #ad6d22; --danger: #be3939;
  --bean-light: #c08a55; --bean-medium: #8a5a33; --bean-dark: #4a2c1a;
  --serif: "Iowan Old Style", Georgia, serif;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
  font-variant-numeric: tabular-nums;
}
:host([panel]) { background: var(--bg); min-height: 100%; }
:host([dark]) {
  color-scheme: dark;
  --bg: #141614; --surface: #20231f; --ink: #f7f4ed; --soft: #bbc0b6; --line: #3b4039;
  --muted: #292d28; --accent: #f3a277; --action: #ad4521;
  --heat: #ffa271; --weight: #85b3ff; --pressure: #66d5b9; --flow: #c499f6;
  --good: #91d7a1; --wash: #29392e; --warning: #eab354; --bean-light: #d3a06c; --bean-medium: #a06d42;
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
ha-card {
  display: block; container: shell / inline-size; color: var(--ink); background: var(--bg);
  font-size: 15px; line-height: 1.45; overflow-wrap: anywhere;
}
:host([panel]) ha-card { border: 0; border-radius: 0; box-shadow: none; }
h2, h3, p, dl, dd, ul { margin: 0; padding: 0; }
h2 { font: bold 33px/1 var(--serif); letter-spacing: -.05em; }
h3 { font-size: 18px; font-weight: 630; letter-spacing: -.02em; }
.facts, .when, .empty, .blend { color: var(--soft); font-size: 14px; }
.icon { width: 20px; height: 20px; fill: currentColor; flex: none; }
.icon.stroke { fill: none; stroke: currentColor; stroke-width: 1.75; stroke-linecap: round; stroke-linejoin: round; }
.layout {
  display: grid; --gap: 24px; --pad: 30px;
  --edge: max(4%, (100% - 1112px) / 2);
  grid-template-columns: auto 1fr auto;
  grid-template-areas: "brand nav controls" "content content content";
  grid-template-rows: auto 1fr;
}
:host([panel]) .layout { min-height: 100dvh; }
.brand, .nav, .controls {
  background: var(--surface); display: flex; align-items: center; gap: 12px;
  border-bottom: 1px solid var(--line); min-height: 78px;
}
.brand { grid-area: brand; padding-inline: max(4cqw, (100cqw - 1112px) / 2) 32px; gap: 9px; }
.brand > .icon { width: 35px; height: 35px; color: var(--accent); }
.menu { display: none !important; }
:host([panel][narrow]) .menu { display: grid !important; margin-left: -6px; }
.nav { grid-area: nav; }
.nav button {
  color: var(--soft); display: flex; align-items: center; justify-content: center;
  font-weight: 550; gap: 8px; padding: 0 10px; align-self: stretch; position: relative;
}
.nav button[aria-current] { color: var(--accent); }
.nav button[aria-current]::after {
  content: ""; height: 3px; position: absolute; inset: auto 4px -1px; background: currentColor;
}
.controls {
  grid-area: controls; justify-content: end; padding-right: max(4cqw, (100cqw - 1112px) / 2);
  font-size: 14px; min-width: 0;
}
.controls .header { min-width: 0; }
.status { display: flex; align-items: center; gap: 9px; text-align: end; }
.status::before { content: ""; width: 8px; height: 8px; border-radius: 50%; background: var(--soft); flex: none; }
.status.ready::before { background: var(--good); box-shadow: 0 0 0 4px var(--wash); }
.status.heating::before { background: var(--warning); }
.status.problem::before { background: var(--danger); }
.status.brewing::before { background: var(--heat); }
.content { grid-area: content; padding: 32px var(--edge); min-width: 0; }
.body { display: grid; grid-template-columns: minmax(0, 1.85fr) minmax(305px, 1fr); align-items: start; gap: var(--gap); }
.instrument, .beans, .history, .rate, .full, .goal, .hint, .app, .notice {
  background: var(--surface); border-radius: 20px; border: 1px solid var(--line);
  padding: var(--pad); min-width: 0; box-shadow: 0 4px 14px #51432204;
}
section, .side { min-width: 0; display: flex; flex-direction: column; gap: 14px; }
.side, .choice { gap: 20px; }
.instrument { container-type: inline-size; }
.beans, .history { max-width: 760px; margin: auto; gap: 22px; }
ha-card:not([data-page="beans"]) .beans, ha-card:not([data-page="history"]) .history,
ha-card:not([data-page="shot"]) .body { display: none; }
.notice, .app { display: flex; flex-direction: row; align-items: center; padding: 16px; margin-bottom: 16px; }
.notice { background: color-mix(in srgb, var(--warning) 12%, var(--surface)); }
.controls .scale { display: flex; flex-direction: row; gap: 7px; align-items: center; border-left: 1px solid var(--line); padding-left: 14px; }
.scaleDetails { flex-direction: row; align-items: center; padding: 12px 16px; }
ha-card:not(.settings-open):not(.retrying) .scaleDetails { display: none; }
.scale strong { font-weight: 500; white-space: nowrap; }
.scale .icon { width: 18px; }
.settings { color: var(--soft); }
.settings-open .settings { color: var(--accent); }
ha-card:not(.settings-open):not(.released) .app { display: none; }
.app { justify-content: space-between; }
.app h3 { font-size: 16px; }
.switch { flex: none; width: 52px; height: 32px; padding: 3px; border-radius: 16px; border: 1px solid var(--soft); }
.switch span { display: block; width: 24px; height: 24px; border-radius: 50%; background: var(--soft); }
.switch[aria-checked="true"] { background: var(--action); border-color: var(--action); }
.switch[aria-checked="true"] span { background: var(--on-accent); transform: translateX(20px); }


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

.split, .plotbar, .keys, .hints, .instant, .prepared, .picker { display: flex; align-items: center; gap: 10px; }
.split, .keys, .plotbar { justify-content: space-between; }
.prepared { color: var(--good); font-weight: 550; font-size: 14px; }
.heading h3, .history .title h3, .beans > .title:first-child h3 {
  font: 600 36px/1.14 var(--serif); letter-spacing: -.042em;
}
.heading .when { margin-top: 5px; }
button.outline, .primary, .quiet, .danger, .chip { display: inline-flex; align-items: center; justify-content: center; gap: 7px; min-height: 44px; }
button.primary, .chip[aria-pressed="true"] { background: var(--action); border-color: var(--action); color: white; }
button.outline[aria-pressed="true"] { color: var(--pressure); background: var(--wash); border-color: currentColor; }
button.star[aria-pressed="true"] .icon, .saved .icon, .row .icon { color: var(--accent); fill: var(--accent); }
.star { flex: none; font-size: 14px; }
.recipe-facts { font-size: 13px; }
.actions { font-size: 14px; }
.history li .row { border-radius: 12px; padding: 14px 12px; }
.history .row[aria-current] { background: var(--wash); }
.history .segments, .segments { flex-wrap: wrap; }
.history .row .facts { margin-top: 4px; }
.beans .mill { padding-block: 4px; }
.stepper .round, .round { width: 40px; height: 40px; }
.tastes { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.tastes .outline { font-size: 14px; min-height: 46px; padding: 6px; overflow-wrap: anywhere; }
.tastes .stroke { width: 18px; color: var(--soft); }
.compact { display: none; }
.recipe.full {
  background-image: url("data:image/svg+xml,${coffeeBranch()}"); background-repeat: no-repeat;
  background-size: clamp(88px, 10cqw, 125px) auto; background-position: top right;
}
.side .recipe, .side .rate, .side .goal { padding: clamp(18px, 2.2vw, 26px); }
.full .summary { padding-right: clamp(63px, 7.5cqw, 95px); min-height: 114px; }
.eyebrow {
  display: flex; align-items: center; gap: 7px; color: var(--accent); text-transform: uppercase;
  letter-spacing: .1em; font-weight: 650; font-size: 11.5px; margin-bottom: 20px;
}
.eyebrow .stroke { width: 17px; }
.recipe h3 { font: 600 31px/1.16 var(--serif); letter-spacing: -.04em; }
.blend { margin-top: 5px; }
.blend strong { color: var(--ink); font-weight: 600; }
.recipe .facts { margin-top: 4px; }
.full .primary { width: 100%; min-height: 48px; margin-top: 17px; font-weight: 600; }
.alternatives { color: var(--soft); font-size: 13px; margin-top: 20px; }
.pairs { display: grid; gap: 8px; margin-top: 10px; }
.pair {
  min-height: 45px; font-size: 14px; font-weight: 540; padding: 7px 10px;
  border: 1px solid var(--line); border-radius: 11px; display: flex; text-align: left; gap: 9px; align-items: center;
}
.pair .icon { color: var(--accent); width: 17px; }
.pair .icon:last-child { margin-left: auto; }
.pair em { color: var(--soft); font-weight: 400; font-style: normal; }
.full .pair em::before { content: " · "; }
.pair:hover, .nav button:hover { color: var(--accent); background: var(--muted); }
.goal .measure { font-size: 42px; }
.goal progress { width: 100%; accent-color: var(--pressure); }
.advice {
  padding: 14px 18px; background: var(--wash); border-radius: 12px; margin-top: 14px;
  font-size: 14px; gap: 5px;
}
.advice h3 { font-size: 13px; font-weight: 500; color: var(--soft); }
.advice .headline { color: var(--good); font-size: 17px; }
.tiles { display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); margin: 8px 0 6px; padding: 21px 0; border-block: 1px solid var(--line); }
.tiles div + div { border-left: 1px solid var(--line); padding-left: 4cqw; }
.tiles dt { color: var(--soft); font-size: 13px; font-weight: 520; margin-bottom: 4px; }
.tiles dd { font-size: clamp(22px,6cqw,39px); line-height: 1.15; font-weight: 540; letter-spacing: -.05em; }
.measure small { font-size: .54em; font-weight: 450; color: var(--soft); letter-spacing: 0; }
.tiles .reference { display: block; font-size: 12px; font-weight: 400; color: var(--soft); letter-spacing: 0; }
.live { margin-top: 4px; padding: 18px 0; border-block: 1px solid var(--line); }
.live .tiles { grid-template-columns: repeat(2, minmax(0,1fr)); padding: 0; border: 0; margin: 0; }
.live .tiles dd { font-size: clamp(40px,13cqw,82px); font-weight: 490; }
.instant { color: var(--soft); margin-top: 12px; font-size: 14px; gap: 4px 16px; flex-wrap: wrap; }
.instant .measure, .instant small { font-size: inherit; color: var(--ink); font-weight: 540; }
.chart { min-width: 0; }
.chart.loading { height: 410px; }
.plotbar { font-size: 13px; color: var(--soft); flex-wrap: wrap; gap: 5px; }
.plotbar .segments { background: var(--muted); }
.plotbar button { padding: 0 10px; min-height: 34px; font-weight: 550; }
.plotbar button[aria-pressed="true"] { background: var(--surface); color: var(--ink); box-shadow: 0 1px 4px #18130321; }
.setpoint { margin-inline-start: auto; display: inline-flex; align-items: center; gap: 6px; }
.setpoint::before { content: ""; width: 16px; border-bottom: 2px dashed var(--heat); }
.stamp { min-width: 56px; padding-inline-start: 7px; border-inline-start: 1px solid var(--line); text-align: end; }
.keys { margin-top: 14px; font-size: 14px; font-weight: 550; }
.combined .keys + .keys { margin-top: 2px; }
.legend { display: inline-flex; align-items: center; gap: 6px; flex-wrap: wrap; line-height: 1.5; }
.legend strong { color: var(--ink); font-weight: 570; }
.legend:nth-child(2) { flex-direction: row-reverse; text-align: end; }
.ref-value { display: block; color: var(--soft); font-weight: 400; font-size: 12px; }
button.legend { min-height: 34px; border-radius: 6px; }
button.legend[aria-pressed="true"] { background: var(--muted); box-shadow: 0 0 0 4px var(--muted); }
.temp { color: var(--heat); }
.pressure { color: var(--pressure); }
.flow { color: var(--flow); }
.weight { color: var(--weight); }
.plot { display: block; width: 100%; height: auto; touch-action: pan-y; cursor: crosshair; margin: 4px 0 0; }
.plot text { fill: currentColor; font-size: 12px; font-variant-numeric: tabular-nums; }
.plot text:not([class]) { fill: var(--soft); }
.grid { stroke: var(--line); }
.grid.vertical { stroke-dasharray: 2 4; opacity: .65; }
.target { fill: none; stroke: currentColor; stroke-width: 1.4; stroke-dasharray: 5 5; opacity: .7; }
.target.weight { stroke-dasharray: 2 4; }
polyline { fill: none; stroke: currentColor; stroke-width: 2.45; stroke-linejoin: round; stroke-linecap: round; }
.combined .series { stroke-width: 2; }
.combined .active { stroke-width: 3; }
polyline.reference { stroke-width: 1.6; stroke-dasharray: 7 3; opacity: .46; }
polyline.heat { color: var(--heat); stroke-width: 2; }
.mark { fill: currentColor; stroke: var(--surface); stroke-width: 1.5; }
.cursor { stroke: var(--soft); stroke-dasharray: 3 3; pointer-events: none; }
.hints {
  flex-wrap: wrap; gap: 6px 16px; margin-top: 13px; padding: 11px 14px;
  font-size: 13px; font-weight: 520; color: var(--soft); background: var(--wash); border-radius: 12px;
}
.hints:empty { display: none; }
.hints .setpoint { margin: 0; }
.hints .weight::before { border-style: dotted; border-width: 0 0 2px; border-color: currentColor; }
.hints button { margin-left: auto; min-height: 36px; }
.picker { font-size: 13px; margin-top: 13px; color: var(--soft); justify-content: center; }
.picker select { max-width: 70%; }
@container (max-width: 960px) {
  .layout { --pad: 21px; --gap: 16px; --edge: 2.5%; }
  .brand { padding-inline: 2.5cqw 15px; }
  .nav { gap: 4px; }
  .nav button { padding: 0 6px; font-size: 14px; }
  .controls { gap: 9px; padding-right: 2.5cqw; }
  .controls .scale { padding-left: 8px; }
  .recipe h3 { font-size: 27px; }
}
@container (max-width: 800px) {
  .layout {
    grid-template-areas: "brand controls" "content content" "nav nav";
    grid-template-columns: auto 1fr; grid-template-rows: auto 1fr auto;
  }
  .nav { position: sticky; bottom: 0; z-index: 3; border-top: 1px solid var(--line); min-height: 58px; gap: 0; }
  .nav button { flex: 1; flex-direction: column; font-size: 12px; gap: 3px; padding: 6px; }
  .nav button[aria-current]::after { display: none; }
  .brand, .controls { min-height: 62px; font-size: 13px; gap: 7px; }
  .brand { padding-right: 5px; }
  .brand h2 { font-size: 26px; }
  .brand > .icon { width: 28px; height: 28px; }
  .controls .scale { font-size: 12px; gap: 4px; }
  .content { padding: 0; }
  .body { display: flex; flex-direction: column; gap: 12px; }
  .body > * { width: 100%; }
  .instrument { border-radius: 0; border-width: 0 0 1px; }
  .side { padding: 0 12px 12px; gap: 12px; }
  .choice { gap: 12px; }
  .has-compact .full { display: none; }
  .has-compact .choice:not(:has(.hint)) { display: none; }
  .recipe.full { background-size: 109px; }
  .full .summary { min-height: 105px; padding-right: 79px; }
  .eyebrow { margin-bottom: 10px; }
  .history, .beans { border: 0; border-radius: 0; }
  .app, .notice { margin: 8px; }
}
@container (max-width: 520px) {
  .layout { --pad: 17px; }
  .controls .scale .icon { width: 15px; }
  .history .row .taste { font-size: 13px; }
  .heading h3, .history .title h3, .beans > .title:first-child h3 { font-size: 28px; }
  .star span { display: none; }
  .star { padding: 0; width: 44px; }
  .when { font-size: 13px; }
  .shot { gap: 13px; }
  .tiles { padding: 14px 0; margin: 2px 0; }
  .tiles div + div { padding-left: 2.8cqw; }
  .tiles dt { font-size: 12px; }
  .tiles dd { font-size: clamp(20px,7cqw,30px); }
  .tiles dd.reference { font-size: 11px; }
  .live .tiles dd { font-size: clamp(37px,14cqw,59px); }
  .instant { gap: 6px 12px; font-size: 13px; }
  .keys { margin-top: 10px; font-size: 12.5px; gap: 4px; }
  .legend { gap: 4px; }
  .plot { margin-top: 2px; }
  .plotbar { font-size: 12px; }
  .plotbar .segments { padding: 2px; }
  .plotbar button { padding: 0 7px; min-height: 36px; }
  .stamp { min-width: 48px; }
  .hints { font-size: 12px; gap: 6px 10px; }
}
@container (max-width: 340px) {
  .plotbar button { padding-inline: 5px; font-size: 11.5px; }
  .keys { font-size: 11.5px; }
  .legend { gap: 3px; }
  .heading h3 { font-size: 25px; }
  .tiles dd { font-size: 19px; }
  .status { font-size: 12px; }
  .brand > .icon { display: none; }
}
@container (max-width: 275px) {
  .tiles { grid-template-columns: repeat(2, 1fr); gap: 10px; }
  .tiles div:nth-child(3) { border: none; padding: 0; }
  .layout { --pad: 10px; }
}
@container shell (max-width: 800px) {
  .compact { display: block; padding-bottom: 14px; border-bottom: 1px solid var(--line); }
  .compact .intro { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
  .compact h3 { font-weight: 630; line-height: 1.25; font-family: inherit; font-size: 17px; }
  .compact .blend { margin-top: 2px; font-size: 12px; }
  .compact .primary { font-size: 14px; flex: none; min-height: 46px; }
  .compact .pairs { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .compact .pair { background: var(--muted); font-size: 13px; line-height: 1.25; text-align: center; justify-content: center; }
  .compact em { display: block; font-size: 12px; }
}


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
.row .preview { grid-column: 1 / -1; display: flex; align-items: center; flex-wrap: wrap; gap: 0 8px; font-size: 12px; }
.row[aria-current] { background: color-mix(in srgb, var(--accent) 12%, transparent); }
.taste { color: var(--soft); }
.taste.good { color: var(--ink); }
.taste.good::before { content: "✓ "; }
`;

const PANEL_STYLE = `
:host { display: block; min-height: 100%; background: var(--primary-background-color); }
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
