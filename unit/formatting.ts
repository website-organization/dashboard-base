import { strict as assert } from "node:assert";
import { hostingBytes, hostingPercent, hostingRate, hostingState } from "../frontends/admin/hosting-format";
import { statisticsRange } from "../frontends/shared/statistics-period";
import { example } from "./frontend";

export async function frontendFormatting(): Promise<void> {
  for (const value of [null, undefined]) {
    await example(`Fehlende Messung ${String(value)}`, () => {
      assert.equal(hostingBytes(value), "unbekannt");
      assert.equal(hostingPercent(value), "unbekannt");
      assert.equal(hostingRate(value), "unbekannt");
    });
  }
  await example("Nullmessung und Einheiten", () => {
    assert.equal(hostingBytes(0), "0 GiB");
    assert.equal(hostingBytes(1024 ** 3), "1 GiB");
    assert.equal(hostingRate(1000000), "1 Mbit/s");
    assert.match(hostingPercent(0.125), /12,5\s*%/);
  });
  await example("Störung und Lastspitze sind keine Kaufempfehlung", () => {
    assert.equal(hostingState("FAULT"), "Technische Störung");
    assert.equal(hostingState("BUSY"), "Vorübergehende Lastspitze");
    assert.equal(hostingState("PREPARE"), "Weiteren Server vorbereiten");
    assert.equal(hostingState("unknown-value"), "Nicht zuverlässig bewertbar");
  });
}

export async function calendarRanges(): Promise<void> {
  const ranges = [
    ["ALL", "", "2026-01-01", {}],
    ["LAST_MONTH", "", "2026-01-01", { from: "2025-12-01", to: "2025-12-31" }],
    ["MONTH", "2024-02", "2026-01-01", { from: "2024-02-01", to: "2024-02-29" }],
    ["THIS_WEEK", "", "2026-01-01", { from: "2025-12-29", to: "2026-01-04" }],
    ["LAST_WEEK", "", "2026-01-01", { from: "2025-12-22", to: "2025-12-28" }],
    ["WEEK", "2020-W53", "2026-01-01", { from: "2020-12-28", to: "2021-01-03" }],
    ["WEEK", "2026-W01", "2026-01-01", { from: "2025-12-29", to: "2026-01-04" }],
    ["THIS_MONTH", "", "2026-06-21", { from: "2026-06-01", to: "2026-06-30" }],
    ["MONTH", "1900-02", "2026-01-01", { from: "1900-02-01", to: "1900-02-28" }],
    ["MONTH", "2000-02", "2026-01-01", { from: "2000-02-01", to: "2000-02-29" }],
    ["LAST_MONTH", "", "2024-03-01", { from: "2024-02-01", to: "2024-02-29" }],
    ["THIS_WEEK", "", "2026-06-21", { from: "2026-06-15", to: "2026-06-21" }],
    ["THIS_WEEK", "", "2026-06-22", { from: "2026-06-22", to: "2026-06-28" }],
    ["WEEK", "2026-W53", "2026-01-01", { from: "2026-12-28", to: "2027-01-03" }],
  ] as const;
  for (const [mode, selected, today, expected] of ranges) {
    await example(`${mode} ${selected || today}`, () => assert.deepEqual(statisticsRange(mode, selected, "", "", today), expected));
  }
  for (const [mode, selected] of [
    ["MONTH", "2026-13"],
    ["MONTH", "2026-00"],
    ["WEEK", "2021-W53"],
    ["WEEK", "2026-W00"],
    ["WEEK", "2026-W54"],
  ]) {
    await example(`Ungültiger Zeitraum ${mode} ${selected}`, () => assert.throws(() => statisticsRange(mode, selected, "", "", "2026-01-01")));
  }
  await example("Eigener Zeitraum einschließlich gleicher Tagesgrenze", () => {
    assert.deepEqual(statisticsRange("CUSTOM", "", "2026-01-01", "2026-01-01", "2026-01-01"), { from: "2026-01-01", to: "2026-01-01" });
    assert.throws(() => statisticsRange("CUSTOM", "", "", "2026-01-01", "2026-01-01"));
    assert.throws(() => statisticsRange("CUSTOM", "", "2026-01-02", "2026-01-01", "2026-01-01"));
  });
  for (const values of [
    ["UNKNOWN", "", "", "", "2026-01-01"],
    ["MONTH", "0000-01", "", "", "2026-01-01"],
    ["THIS_MONTH", "", "", "", "2026-02-30"],
    ["THIS_WEEK", "", "", "", "invalid"],
    ["CUSTOM", "", "2026-02-30", "2026-03-01", "2026-01-01"],
    ["CUSTOM", "", "2026-02-01", "2026-02-30", "2026-01-01"],
    ["CUSTOM", "", "1900-02-29", "1900-03-01", "2026-01-01"],
    ["CUSTOM", "", "0000-01-01", "0001-01-01", "2026-01-01"],
  ] as const) {
    await example(`Ungültige Datumsklasse ${values.join(" / ")}`, () => {
      assert.throws(() => statisticsRange(values[0], values[1], values[2], values[3], values[4]));
    });
  }
}
