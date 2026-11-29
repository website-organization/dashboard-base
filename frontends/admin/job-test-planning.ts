import type { JobTestPlanning } from "./generated/models/JobTestPlanning";
import type { JobPlanningScope } from "./generated/models/JobPlanningScope";
import { planningScope } from "./job-planning-scope";

export function jobTestPlanning(value: JobTestPlanning | null, plan: (scope: JobPlanningScope) => HTMLElement): HTMLElement {
  const section = document.createElement("section");
  section.className = "job-planning";
  const heading = document.createElement("h4");
  const cases = value?.scopes.reduce((sum, scope) => sum + (scope.occurrences ?? 0), 0) ?? 0;
  heading.textContent = value
    ? `${value.planned_pages} von ${value.total_pages} Seitenprüfplänen erstellt · ${cases} Prüffälle`
    : "Noch keine seitenspezifischen Prüfplanungsdaten vorhanden.";
  section.append(heading);
  if (!value) return section;
  const note = document.createElement("p");
  note.textContent = "Hier werden Prüfschritte und Soll-Ergebnisse geplant. Bestanden sind sie erst nach der anschließenden Prüfung.";
  section.append(note);
  if (value.notice) {
    const notice = document.createElement("p");
    notice.textContent = value.notice;
    section.append(notice);
  }
  const list = document.createElement("div");
  list.className = "job-planning-scopes";
  for (const scope of value.scopes) list.append(planningScope(scope, plan, "test"));
  section.append(list);
  return section;
}
