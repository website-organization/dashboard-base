import { planningDetails, planningText } from "./job-website-mapping";

export function inspectionRecords(value: unknown): Record<string, unknown>[] {
  return Array.isArray(value)
    ? (value as unknown[]).filter((entry): entry is Record<string, unknown> => !!entry && typeof entry === "object" && !Array.isArray(entry))
    : [];
}

function inspectionText(value: unknown, fallback: string): string {
  return typeof value === "string" ? value : typeof value === "number" ? String(value) : fallback;
}

export function jobInspectionElements(parent: HTMLElement, value: Record<string, unknown>, key: string): void {
  const entries = inspectionRecords(value.checked_elements);
  const label =
    value.evaluation_incomplete === true
      ? "Prüfliste · Auswertung unvollständig"
      : value.categories_ready === true
        ? "Überprüfte Elemente"
        : "Zu prüfende Elemente";
  const panel = planningDetails(`${label} · ${entries.length}`, key + "-elements");
  panel.className = "job-inspection-section";
  if (typeof value.selection_reason === "string") panel.append(planningText(`Auswahl: ${value.selection_reason}`));
  if (!entries.length) panel.append(planningText("Die vollständige Liste erscheint nach Prompt 1 auf einmal."));
  const list = document.createElement("ol");
  for (const entry of entries) {
    const item = document.createElement("li");
    item.append(planningText(inspectionText(entry.label, inspectionText(entry.id, "Element"))));
    if (typeof entry.check === "string") item.append(planningText(entry.check));
    list.append(item);
  }
  panel.append(list);
  parent.append(panel);
}

export function jobInspectionCategories(parent: HTMLElement, value: Record<string, unknown>, key: string): void {
  const elements = new Map(inspectionRecords(value.checked_elements).map((entry) => [String(entry.id), String(entry.label ?? entry.id)]));
  for (const [field, label] of [
    ["errors", "Fehler"],
    ["interesting", "Interessant"],
    ["notes", "Notizen"],
  ]) {
    const entries = inspectionRecords(value[field]);
    const panel = planningDetails(`${label} · ${entries.length}`, key + "-" + field);
    panel.className = "job-inspection-section";
    if (value.evaluation_incomplete === true) panel.append(planningText("Vorläufige Einordnung: Die Auswertung enthält noch Zuordnungsfehler."));
    else if (value.categories_ready !== true) panel.append(planningText("Alle drei Listen erscheinen gemeinsam nach Prompt 2."));
    else if (!entries.length) panel.append(planningText(`Keine Einträge unter „${label}“.`));
    const list = document.createElement("ul");
    for (const entry of entries) {
      const item = document.createElement("li");
      item.append(planningText(inspectionText(entry.message, inspectionText(entry.problem, inspectionText(entry.reason, "Eintrag")))));
      const evidence = entry.resolution_evidence ?? entry.evidence;
      if (typeof evidence === "string") item.append(planningText(`Nachweis: ${evidence}`));
      if (typeof entry.expected === "string" && field === "errors") item.append(planningText(`Erwartet: ${entry.expected}`));
      if (Array.isArray(entry.element_ids)) {
        const names = (entry.element_ids as unknown[]).map((identifier) => elements.get(String(identifier)) ?? String(identifier));
        item.append(planningText(`Elemente: ${names.join("; ")}`));
      }
      list.append(item);
    }
    panel.append(list);
    parent.append(panel);
  }
}
