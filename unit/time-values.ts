import { strict as assert } from "node:assert";
import { jobDate, jobDuration, jobTiming } from "../frontends/admin/job-format";
import { websiteDeadline } from "../frontends/admin/website-deadline";
import { describeHealth } from "../frontends/admin/website-health";
import type { JobRecord } from "../frontends/admin/generated/models/JobRecord";
import type { WebsiteHealthRecord } from "../frontends/admin/generated/models/WebsiteHealthRecord";
import { example } from "./frontend";

export async function websiteDeadlines(): Promise<void> {
  const now = Date.parse("2026-01-01T12:00:00Z");
  await example("Fehlende oder ungültige Frist", () => {
    assert.equal(websiteDeadline(null, "hours", now), "Keine Frist hinterlegt");
    assert.equal(websiteDeadline("invalid", "hours", now), "Zeitpunkt nicht verfügbar");
  });
  for (const [milliseconds, expected] of [
    [-1, 0],
    [0, 0],
    [1, 1],
    [3600000, 1],
    [3600001, 2],
  ]) {
    await example(`Stundenfrist ${milliseconds} ms`, () => {
      assert.equal(websiteDeadline(new Date(now + milliseconds).toISOString(), "hours", now), `${expected} Std.`);
    });
  }
  for (const [milliseconds, expected] of [
    [-1, 0],
    [0, 0],
    [1, 1],
    [86400000, 1],
    [86400001, 2],
  ]) {
    await example(`Tagesfrist ${milliseconds} ms`, () => {
      assert.equal(websiteDeadline(new Date(now + milliseconds).toISOString(), "days", now), `${expected} Tage`);
    });
  }
}

export async function jobTimes(): Promise<void> {
  const start = "2026-01-01T12:00:00Z";
  for (const [seconds, expected] of [
    [-1, "0 Sekunden"],
    [0, "0 Sekunden"],
    [59, "59 Sekunden"],
    [60, "1 Minuten"],
    [3599, "59 Minuten"],
    [3600, "1 Stunden 0 Minuten"],
    [3661, "1 Stunden 1 Minuten"],
  ] as const) {
    await example(`Auftragsdauer ${seconds} s`, () => {
      assert.equal(jobDuration(start, new Date(Date.parse(start) + seconds * 1000).toISOString()), expected);
    });
  }
  for (const [from, to] of [
    [null, start],
    ["invalid", start],
    [start, "invalid"],
  ]) {
    await example(`Nicht berechenbare Auftragsdauer ${String(from)} / ${String(to)}`, () => {
      assert.equal(jobDuration(from, to), "Dauer nicht überliefert");
    });
  }
  await example("Deutsche Auftragszeit verwendet Berliner Zeitzone", () => {
    assert.match(jobDate(start), /13:00:00/);
    assert.match(jobDate("2026-07-01T12:00:00Z"), /14:00:00/);
    assert.equal(jobDate(null), "Nicht überliefert");
    assert.equal(jobDate("invalid"), "Nicht überliefert");
  });
  const original = Date.now;
  try {
    Date.now = () => Date.parse(start) + 90000;
    for (const status of ["RUNNING", "PENDING", "DONE"]) {
      await example(`Aktiver oder beendeter Zeitstatus ${status}`, () => {
        const job: JobRecord = {
          id: 1,
          kind: "BUILD",
          label: "Own build",
          status,
          status_label: status,
          attempts: 1,
          last_error: null,
          reason: null,
          step: "Own step",
          system: false,
          customer_id: null,
          target_id: null,
          customer_name: null,
          slug: null,
          domain: null,
          report_bytes: 0,
          report_file_bytes: 0,
          reports_deleted: false,
          paused: false,
          data_cleaned: null,
          cleanup_pending: false,
          can_cleanup: false,
          can_delete: false,
          deletion_pending: false,
          can_retry: false,
          retry_blocked_reason: null,
          at: start,
          available_at: start,
          created_at: start,
          started_at: start,
          finished_at: null,
          website_available: false,
          review_url: null,
        };
        const description = jobTiming(job);
        assert.match(description, status === "RUNNING" ? /^Läuft seit/ : status === "PENDING" ? /^Eingereiht seit/ : /^Beendet:/);
        if (status !== "DONE") assert.match(description, /1 Minuten$/);
      });
    }
  } finally {
    Date.now = original;
  }
}

export async function healthDescriptions(): Promise<void> {
  const base: WebsiteHealthRecord = { status: "NEVER", checked_at: null, url: null, commit: null, sequence: null, stale: false, failures: [] };
  await example("Ungeprüft ist kein erfolgreicher Healthcheck", () => assert.equal(describeHealth(base), "Noch nie geprüft."));
  await example("Erfolgreich und ohne Zeitpunkt bleiben unterscheidbar", () => {
    assert.equal(describeHealth({ ...base, status: "PASSED" }), "Erfolgreich · Zeitpunkt fehlt");
  });
  await example("Fehler, Veraltung und konkrete Ursachen erhalten", () => {
    const description = describeHealth({ ...base, status: "FAILED", checked_at: "2026-01-01T12:00:00Z", stale: true, failures: ["Own error"] });
    assert.match(description, /^Fehlgeschlagen/);
    assert.match(description, /Veraltet/);
    assert.match(description, /Own error/);
    assert.match(description, /12:00:00/);
  });
  await example("Ungültiger Prüfzeitpunkt wird verständlich angezeigt", () => {
    assert.equal(describeHealth({ ...base, status: "FAILED", checked_at: "invalid" }), "Fehlgeschlagen · Zeitpunkt nicht verfügbar");
  });
}
