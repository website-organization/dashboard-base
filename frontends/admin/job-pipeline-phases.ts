import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import { jobDate } from "./job-format";

const labels = {
  PENDING: "Ausstehend",
  RUNNING: "Läuft",
  PASSED: "Bestanden",
  FAILED: "Fehlgeschlagen",
  BLOCKED: "Nicht ausführbar",
  COMPLETED: "Abgeschlossen",
  REUSED: "Übernommen",
};

export function jobPipelinePhases(records: { [key: string]: JobPipelinePhase }): HTMLElement {
  const list = document.createElement("ol");
  for (const phase of Object.values(records)) {
    const item = document.createElement("li");
    const title = document.createElement("strong");
    title.textContent = `${phase.label}: ${labels[phase.status]}`;
    item.append(title);
    if (phase.reason) {
      const reason = document.createElement("p");
      reason.textContent = phase.reason;
      item.append(reason);
    }
    const actions = document.createElement("ul");
    for (const action of phase.actions) {
      const entry = document.createElement("li");
      entry.textContent = `${action.name}: ${labels[action.status]}${action.reused ? " · Übernommen" : ""}`;
      const time = document.createElement("p");
      time.textContent = `${jobDate(action.started_at ?? null)} – ${jobDate(action.finished_at ?? null)}`;
      entry.append(time);
      if (action.reason) {
        const details = document.createElement("pre");
        details.textContent = action.reason;
        entry.append(details);
      }
      actions.append(entry);
    }
    item.append(actions);
    list.append(item);
  }
  return list;
}
