import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import { jobDate, jobDuration } from "./job-format";

const labels = {
  UNKNOWN: "Nicht überliefert",
  PENDING: "Ausstehend",
  RUNNING: "Läuft",
  PASSED: "Bestanden",
  FAILED: "Fehlgeschlagen",
  BLOCKED: "Nicht ausführbar",
  COMPLETED: "Abgeschlossen",
  REUSED: "Übernommen",
};
const names = ["Erfassung", "Nachbauplanung", "Umsetzung", "Prüfplanerstellung", "Prüfung"];

function duration(phase: JobPipelinePhase): string {
  if (!phase.started_at || (!phase.finished_at && phase.status !== "RUNNING")) return "Nicht überliefert";
  const elapsed = (phase.finished_at ? Date.parse(phase.finished_at) : Date.now()) - Date.parse(phase.started_at);
  if (!Number.isFinite(elapsed)) return "Nicht überliefert";
  const seconds = Math.max(0, Math.floor(elapsed / 1000));
  return `${Math.floor(seconds / 3600)} h ${Math.floor((seconds % 3600) / 60)} min ${seconds % 60} s`;
}

function proof(value: string, key: string): HTMLDetailsElement {
  const details = document.createElement("details");
  details.dataset.panelKey = key;
  const title = document.createElement("summary");
  title.textContent = "Technischer Befund";
  details.append(title);
  let rendered = false;
  details.addEventListener("toggle", () => {
    if (!details.open || rendered) return;
    rendered = true;
    const text = document.createElement("pre");
    text.textContent = value;
    details.append(text);
  });
  return details;
}

export function jobPipelinePhases(records: { [key: string]: JobPipelinePhase }, extra: (index: number) => HTMLElement): HTMLElement {
  const list = document.createElement("ol");
  list.className = "job-phases";
  for (const [index, name] of names.entries()) {
    const phase = records[String(index)] ?? {
      label: name,
      status: "PENDING",
      started_at: null,
      finished_at: null,
      reused: false,
      actions: [],
    };
    const item = document.createElement("li");
    item.dataset.status = phase.status;
    const details = document.createElement("details");
    details.dataset.panelKey = `phase-${index}`;
    const title = document.createElement("summary");
    const label = document.createElement("strong");
    label.textContent = `${name} · ${labels[phase.status]}${phase.reused ? " · Übernommen" : ""}`;
    const timing = document.createElement("span");
    timing.className = "job-phase-timing";
    const started = phase.started_at ? jobDate(phase.started_at) : phase.status === "UNKNOWN" ? "Nicht überliefert" : "Noch nicht gestartet";
    const ended = phase.finished_at ? jobDate(phase.finished_at) : phase.status === "RUNNING" ? "Läuft" : "Nicht überliefert";
    timing.textContent = `Dauer: ${duration(phase)} · Start: ${started} · Ende: ${ended}`;
    title.append(label, timing);
    details.append(title);
    if (index === 4) details.append(extra(index));
    const technical = document.createElement(index === 4 ? "details" : "div");
    if (index === 4) {
      technical.dataset.panelKey = "inspection-technical";
      const summary = document.createElement("summary");
      summary.textContent = "Technisches Prüfprotokoll";
      technical.append(summary);
    }
    if (phase.reason) {
      const reason = document.createElement("p");
      reason.textContent = phase.reason;
      technical.append(reason);
    }
    const actions = document.createElement("ul");
    for (const [number, action] of phase.actions.entries()) {
      const entry = document.createElement("li");
      const names: Record<string, string> = { shared_dependencies: "Gemeinsame Grundlagen", rebuild_plan: "Teilpläne und Gesamtplan" };
      entry.textContent = `${names[action.name] ?? action.name}: ${labels[action.status]}${action.reused ? " · Übernommen" : ""}`;
      const time = document.createElement("p");
      time.textContent = `Start: ${jobDate(action.started_at ?? null)} · Ende: ${jobDate(action.finished_at ?? null)}`;
      if (action.started_at && (action.finished_at || action.status === "RUNNING"))
        time.append(document.createTextNode(` · Dauer: ${jobDuration(action.started_at, action.finished_at ?? null)}`));
      entry.append(time);
      if (action.reason) entry.append(proof(action.reason, `phase-${index}-action-${number}`));
      actions.append(entry);
    }
    if (phase.actions.length) technical.append(actions);
    else {
      const empty = document.createElement("p");
      empty.textContent = phase.status === "UNKNOWN" ? "Aktionsdetails nicht mehr überliefert." : "Noch keine Aktionen protokolliert.";
      technical.append(empty);
    }
    if (phase.findings && phase.findings !== "[]") technical.append(proof(phase.findings, `phase-${index}-findings`));
    details.append(technical);
    if (index !== 4) details.append(extra(index));
    item.append(details);
    list.append(item);
  }
  return list;
}
