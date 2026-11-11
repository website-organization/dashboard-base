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
}
