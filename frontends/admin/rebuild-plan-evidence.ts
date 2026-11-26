import type { RebuildPlanEvidence } from "./generated/models/RebuildPlanEvidence";

const scopeLabels = {
  PENDING: "Planung dieser Seite ausstehend",
  PROPOSED: "Vorschlag gespeichert; unabhängige Prüfung ausstehend",
  PLANNED: "Nachbauplan dieser Seite erstellt; Prüfung folgt nach der Umsetzung",
  READY: "Nachbauplan dieser Seite unabhängig geprüft",
  BLOCKED: "Nachbauplan dieser Seite enthält offene Punkte",
};
const overallLabels = {
  PLANNED: "Der Gesamtplan ist erstellt; als Nächstes folgt die Umsetzung.",
  PLANNING: "Der Gesamtplan wird erstellt.",
  BLOCKED: "Der Gesamtplan enthält offene Punkte; die Generierung ist gesperrt.",
  APPROVED: "Der Gesamtplan ist freigegeben; die erzeugte Website benötigt anschließend ihre vollständige Abnahme.",
  INVALID: "Der Gesamtplan benötigt eine erneute Prüfung.",
};

export function rebuildPlanEvidence(record?: RebuildPlanEvidence | null): HTMLElement {
  const section = document.createElement("section");
  const heading = document.createElement("h3");
  heading.textContent = "Nachbauplan";
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  section.append(heading, status);
  if (!record) {
    status.textContent = "Für diese Originalseite liegt noch kein Nachbauplan vor.";
    return section;
  }
  status.textContent = `${scopeLabels[record.scope_status]} · ${overallLabels[record.overall_status]}`;
  for (const value of [record.overview, record.layout]) {
    if (!value) continue;
    const text = document.createElement("p");
    text.textContent = value;
    section.append(text);
  }
  if (record.improvements.length) {
    const list = document.createElement("ul");
    for (const value of record.improvements) {
      const item = document.createElement("li");
      item.textContent = value;
      list.append(item);
    }
    section.append(list);
  }
  if (record.blockers.length) {
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = `Offene Punkte (${record.blockers.length})`;
    const list = document.createElement("ol");
    for (const blocker of record.blockers) {
      const item = document.createElement("li");
      item.textContent = `${blocker.reason} Nächster Schritt: ${blocker.next_action} (${blocker.subject})`;
      list.append(item);
    }
    details.append(summary, list);
    section.append(details);
  }
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "Vollständige Planentscheidung und unabhängige Bewertung anzeigen";
  const evidence = document.createElement("pre");
  evidence.textContent = JSON.stringify(record.record, null, 2);
  details.append(summary, evidence);
  section.append(details);
  return section;
}
