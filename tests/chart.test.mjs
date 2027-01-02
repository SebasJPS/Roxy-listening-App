import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { runInNewContext } from "node:vm";

// Dieselben Funktionen wie in der Karte, ohne ein Browserfenster oder Home Assistant.
const file = new URL("../custom_components/roxy/frontend/roxy-barista-card.js", import.meta.url);
const { chartScales, nearest } = runInNewContext(
  readFileSync(file, "utf8") + "\n({chartScales, nearest})",
  { HTMLElement: class {}, customElements: { get: () => true } },
);

const curve = {
  time_s: [0, 5, 24.9],
  temp: [79, 91.5, 92],
  temp_target: [90, 92, 95],
  weight: [0, 3, 28.7],
  pressure: [0, 6, 6.4],
  flow: [0, 4.5, 1.5],
};

test("Beide Achsen eines Paars teilen sich die Rasterlinien und zeigen die Sollwerte", () => {
  const { series, end, interval } = chartScales(curve, null, 65, false, 644);
  assert.equal(series.temp.ticks, series.weight.ticks);
  assert.equal(series.pressure.ticks, series.flow.ticks);
  assert.ok(series.temp.low < 79 && series.temp.high > 95);
  assert.ok(series.weight.high >= 65);
  assert.equal(end, 25);
  assert.equal(interval, 5);
});

test("Bei ausgeblendeter Vorlage bleiben die Skalen des Bezugs sichtbar", () => {
  const hidden = chartScales(curve, false, 36, false, 330);
  assert.deepEqual(hidden, chartScales(curve, null, 36, false, 330));
});

test("Auch auf dem Handy bleiben die längere Vorlage und ihre Spitzen sichtbar", () => {
  const template = { time_s: [0, 53], temp: [96, 97], weight: [0, 87], pressure: [0, 12], flow: [0, 6.3] };
  const { series, end, interval } = chartScales(curve, template, 36, false, 284);
  assert.ok(end >= 53 && end / interval <= 4);
  for (const [key, scale] of Object.entries(series)) {
    assert.ok(scale.high >= template[key][1], key);
  }
});

test("Beim ersten Livewert ist die Zeitachse stabil und die Temperatur ablesbar", () => {
  const first = { time_s: [0], temp: [92], temp_target: [92], weight: [0], pressure: [0], flow: [0] };
  const { series, end } = chartScales(first, null, 0, true, 330);
  assert.equal(end, 30);
  assert.ok(series.temp.low < 92 && series.temp.high > 92);
  for (const scale of Object.values(series)) assert.ok(scale.high > scale.low);
});

test("Fehlende oder unvollständige Temperaturdaten ergeben keine erfundene Kurve", () => {
  for (const temp of [undefined, [], [91.5]]) {
    const { series } = chartScales({ ...curve, temp }, curve, 36, false, 330);
    assert.deepEqual(Object.keys(series), ["weight", "pressure", "flow"]);
  }
});

test("Der Cursor folgt dem nächsten echten Messpunkt auch bei ungleichen Zeitabständen", () => {
  assert.equal(nearest(curve.time_s, -1), 0);
  assert.equal(nearest(curve.time_s, 10), 1);
  assert.equal(nearest(curve.time_s, 16), 2);
  assert.equal(nearest(curve.time_s, 35), 2);
});
