import { inspectionRecords } from "./job-inspection-elements";
import { planningDetails, planningText } from "./job-website-mapping";

export function jobInspectionContext(parent: HTMLElement, value: Record<string, unknown>, key: string): void {
  for (const [field, title] of [
    ["execution_errors", "Probleme des Prüfablaufs · kein Nachweis eines Websitefehlers"],
    ["inherited_phase_errors", "Übernommene Phasenfehler · keine neuen Prüfergebnisse"],
  ]) {
    const entries = inspectionRecords(value[field]);
    if (!entries.length) continue;
    const group = planningDetails(title, `${key}-${field}`);
    for (const entry of entries) {
      const item = document.createElement("div");
      for (const [field, label] of [
        ["path", "Seite"],
        ["width", "Browserbreite"],
        ["problem", "Problem"],
        ["evidence", "Nachweis"],
      ]) {
        const content = entry[field];
        if (typeof content === "string" || typeof content === "number") item.append(planningText(`${label}: ${content}`));
      }
      if (field === "inherited_phase_errors") {
        item.append(planningText(`Codevalidierung: ${entry.code_validation ? "Bestanden" : "Kein gespeicherter Nachweis"}`));
        item.append(
          planningText(`Aktuelle Browserprüfung: ${entry.browser_status === "NOT_CHECKED" ? "Nicht geprüft" : String(entry.browser_status)}`),
        );
      }
      group.append(item);
    }
    parent.append(group);
  }
  if (Array.isArray(value.not_checked_pages) && value.not_checked_pages.length) {
    const group = planningDetails("Seiten außerhalb der Stichprobe · nicht geprüft", `${key}-not-checked`);
    for (const path of value.not_checked_pages as unknown[]) if (typeof path === "string") group.append(planningText(path));
    parent.append(group);
  }
}
