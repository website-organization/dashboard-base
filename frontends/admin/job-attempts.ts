import type { JobDetails } from "./generated/models/JobDetails";
import { jobDate, jobDuration } from "./job-format";

export function jobAttempts(records: JobDetails["attempts"], groupWaiting = true): HTMLElement {
  const list = document.createElement("ol");
  list.className = "job-attempts";
  const labels = {
    RUNNING: "Läuft",
    DONE: "Erfolgreich",
    COMPLETED: "Abgeschlossen mit Fehlern",
    FAILED: "Fehlgeschlagen",
    CANCELLED: "Abgebrochen",
    DEFERRED: "Wegen Abhängigkeit zurückgestellt",
    INTERRUPTED: "Ausführung unterbrochen",
    UNKNOWN: "Ergebnis nicht überliefert",
  };
  const groups: Array<JobDetails["attempts"]> = [];
  for (const attempt of records) {
    const previous = groups.at(-1);
    if (groupWaiting && attempt.result === "DEFERRED" && previous?.[0].result === "DEFERRED" && previous[0].error === attempt.error)
      previous.push(attempt);
    else groups.push([attempt]);
  }
  for (const group of groups) {
    const attempt = group[0];
    if (!attempt) continue;
    const item = document.createElement("li");
    if (group.length > 1) {
      const details = document.createElement("details");
      details.dataset.panelKey = `waiting-${attempt.number}`;
      const title = document.createElement("summary");
      title.textContent = `Wartephase · ${group.length} Statusabfragen`;
      const timing = document.createElement("p");
      timing.textContent = `${jobDate(attempt.started_at)} → ${jobDate(group.at(-1)?.ended_at ?? null)}`;
      details.append(title, timing);
      let rendered = false;
      details.addEventListener("toggle", () => {
        if (!details.open || rendered) return;
        rendered = true;
        details.append(jobAttempts(group, false));
      });
      item.append(details);
      list.append(item);
      continue;
    }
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
