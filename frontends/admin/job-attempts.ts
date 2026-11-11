import type { JobDetails } from "./generated/models/JobDetails";
import { jobDate, jobDuration } from "./job-format";

export function jobAttempts(records: JobDetails["attempts"]): HTMLElement {
  const list = document.createElement("ol");
  list.className = "job-attempts";
  const labels = {
    RUNNING: "Läuft",
    DONE: "Erfolgreich",
    FAILED: "Fehlgeschlagen",
    CANCELLED: "Abgebrochen",
    DEFERRED: "Wegen Abhängigkeit zurückgestellt",
    INTERRUPTED: "Ausführung unterbrochen",
    UNKNOWN: "Ergebnis nicht überliefert",
  };
  for (const attempt of records) {
    const item = document.createElement("li");
    const title = document.createElement("strong");
    title.textContent = `Versuch ${attempt.number} · ${labels[attempt.result]}`;
    const timing = document.createElement("p");
    const duration = attempt.ended_at || attempt.result === "RUNNING" ? jobDuration(attempt.started_at, attempt.ended_at) : "Dauer unbekannt";
    timing.textContent = `${jobDate(attempt.started_at)} → ${jobDate(attempt.ended_at)} · ${duration}`;
    if (attempt.result === "RUNNING") timing.textContent = `Seit ${jobDate(attempt.started_at)} · ${duration}`;
    item.append(title, timing);
    if (attempt.error) {
      const error = document.createElement("p");
      error.textContent = `Technischer Nachweis: ${attempt.error}`;
      item.append(error);
    }
    if (attempt.legacy) {
      const note = document.createElement("small");
      note.textContent = "Aus vorhandenem Protokoll übernommen. Fehlende Zeiten werden nicht ergänzt.";
      item.append(note);
    }
    list.append(item);
  }
  if (records.length === 0) {
    const empty = document.createElement("p");
    empty.textContent = "Noch kein Ausführungsversuch protokolliert.";
    return empty;
  }
  return list;
}
