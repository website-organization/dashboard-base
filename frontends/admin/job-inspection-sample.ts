import { planningText } from "./job-website-mapping";

export function jobInspectionSample(parent: HTMLElement, value: unknown): void {
  if (!value || typeof value !== "object" || Array.isArray(value)) return;
  const sample = value as Record<string, unknown>;
  if (sample.mode !== "SAMPLE") return;
  parent.append(planningText("Bestanden bedeutet: In der geprüften Stichprobe wurden keine offenen Probleme gefunden."));
  for (const [selected, available, label] of [
    ["selected_pages", "available_pages", "Originalseiten"],
    ["selected_positions", "available_positions", "Mappingpositionen"],
    ["selected_elements", "available_elements", "Inhalte"],
    ["selected_functions", "available_functions", "Funktionen"],
  ]) {
    if (typeof sample[selected] === "number" && typeof sample[available] === "number") {
      parent.append(planningText(`${label}: ${sample[selected]} von ${sample[available]} ausgewählt`));
    }
  }
  if (Array.isArray(sample.page_urls)) parent.append(planningText(`Originalseiten: ${sample.page_urls.join(", ")}`));
  if (Array.isArray(sample.position_ids)) {
    const positions = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "Ausgewählte Mappingpositionen";
    positions.append(summary, planningText(sample.position_ids.join("\n")));
    parent.append(positions);
  }
  if (sample.pages && typeof sample.pages === "object" && !Array.isArray(sample.pages)) {
    for (const [page, scope] of Object.entries(sample.pages)) {
      const section = document.createElement("section");
      section.append(planningText(`Vorschauseite: ${page}`));
      jobInspectionSample(section, scope);
      parent.append(section);
    }
  }
}
