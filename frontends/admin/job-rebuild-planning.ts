import type { JobRebuildPlanning } from "./generated/models/JobRebuildPlanning";
import type { JobPlanningScope } from "./generated/models/JobPlanningScope";
import { planningScope, planningStatuses } from "./job-planning-scope";

export function jobRebuildPlanning(value: JobRebuildPlanning | null, plan: (scope: JobPlanningScope) => HTMLElement): HTMLElement {
  const section = document.createElement("section");
  section.className = "job-planning";
  if (!value) {
    section.textContent = "Keine zusätzlichen Planungsdaten für diese Schleife überliefert.";
    return section;
  }
  const global = value.scopes.find((scope) => scope.key === "global");
  const heading = document.createElement("h4");
  const globalStatus = global ? planningStatuses[global.status] : "Offen";
  heading.textContent = `${value.planned_pages} von ${value.total_pages} Teilplänen erstellt · Gesamtplan: ${globalStatus}`;
  section.append(heading);
  if (value.notice) {
    const note = document.createElement("p");
    note.textContent = value.notice;
    section.append(note);
  }
  const meaning = document.createElement("p");
  meaning.className = "muted";
  meaning.textContent = "Erstellt bedeutet geplant. Umsetzung und abschließende Prüfung folgen in den späteren Phasen.";
  section.append(meaning);
  if (value.parallelism !== null) {
    const mode = document.createElement("p");
    mode.textContent = `Bis zu ${value.parallelism} Planentwürfe parallel, soweit ihre Abhängigkeiten es erlauben.`;
    section.append(mode);
  }
  if (value.shared_files.length) {
    const shared = document.createElement("details");
    shared.dataset.panelKey = "planning-shared";
    const title = document.createElement("summary");
    title.textContent = `Verfügbare gemeinsame Bausteine (${value.shared_files.length})`;
    const files = document.createElement("ul");
    for (const path of value.shared_files) {
      const item = document.createElement("li");
      item.textContent = path;
      files.append(item);
    }
    shared.append(title, files);
    section.append(shared);
  }
  const title = document.createElement("h4");
  title.textContent = "Teilpläne";
  const list = document.createElement("div");
  list.className = "job-planning-scopes";
  for (const scope of value.scopes.filter((scope) => scope.key !== "global")) list.append(planningScope(scope, plan));
  section.append(title, list);
  if (global) section.append(planningScope(global, plan));
  const errors = document.createElement("p");
  const failed = value.scopes.filter((scope) => scope.status === "FAILED" || scope.status === "BLOCKED").length;
  const corrections = value.scopes.reduce((sum, scope) => sum + scope.corrections, 0);
  errors.textContent = `Fehler und Wiederholungen: ${failed} Bereiche mit Fehlern · ${corrections} protokollierte Korrekturen`;
  section.append(errors);
  return section;
}
