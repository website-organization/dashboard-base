import type { WebsiteHealthRecord } from "./generated/models/WebsiteHealthRecord";

export function describeHealth(record: WebsiteHealthRecord): string {
  if (record.status === "NEVER") return "Noch nie geprüft.";
  const status = record.status === "PASSED" ? "Erfolgreich" : "Fehlgeschlagen";
  const date = record.checked_at ? new Date(record.checked_at) : null;
  const when = !date
    ? "Zeitpunkt fehlt"
    : Number.isFinite(date.getTime())
      ? date.toLocaleString("de-DE", { timeZoneName: "short" })
      : "Zeitpunkt nicht verfügbar";
  const stale = record.stale ? " · Veraltet oder nicht mehr dem aktuellen Website-Stand und Prüfziel zugeordnet" : "";
  const failures = record.failures.length ? ` · ${record.failures.join(" ")}` : "";
  return `${status} · ${when}${stale}${failures}`;
}
