import type { JobWebsitePlanningStage } from "./generated/models/JobWebsitePlanningStage";
import { planningDetails, planningText } from "./job-website-mapping";

const labels: Record<string, string> = {
  overall_effect: "Gesamtwirkung",
  visual_hierarchy: "Visuelle Hierarchie",
  navigation: "Seitenaufbau und Navigation",
  typography: "Typografie",
  colors: "Farben",
  spacing: "Abstände",
  content_widths: "Inhaltsbreiten",
  imagery: "Bildsprache",
  recurring_elements: "Wiederkehrende Elemente",
  desktop: "Desktop",
  mobile: "Mobil",
};

function record(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
}

export function jobDesignDiagnostics(stage: JobWebsitePlanningStage): HTMLElement {
  const content = document.createElement("section");
  for (const error of stage.validation_errors ?? []) content.append(planningText(`Prüffehler: ${error}`));
  if (stage.status === "COMPLETED") return content;
  const response = stage.attempted_response;
  if (response === null || response === undefined) {
    if (stage.status === "FAILED")
      content.append(
        planningText("Die erzeugte Designantwort wurde für diesen Durchlauf nicht gespeichert. Konkrete Seitenverweise sind nicht überliefert."),
      );
    return content;
  }
  const draft = planningDetails("Erzeugter Designentwurf · nicht freigegeben", "website-design-draft");
  try {
    const parsed: unknown = JSON.parse(response);
    const value = record(parsed);
    for (const [key, label] of Object.entries(labels)) {
      if (typeof value[key] === "string") draft.append(planningText(`${label}: ${value[key]}`));
    }
    if (Array.isArray(value.pages)) {
      for (const [index, raw] of (value.pages as unknown[]).entries()) {
        const page = record(raw);
        const label = typeof page.title === "string" ? page.title : `Seite ${index + 1}`;
        const detail = planningDetails(label, `website-design-draft-page-${index}`);
        for (const [key, name] of Object.entries({ id: "Kennung", path: "Seitenpfad", purpose: "Zweck" })) {
          if (typeof page[key] === "string") detail.append(planningText(`${name}: ${page[key]}`));
        }
        if (Array.isArray(page.links)) detail.append(planningText(`Verweise auf Zielseiten: ${JSON.stringify(page.links)}`));
        draft.append(detail);
      }
    }
  } catch {
    draft.append(planningText("Die gespeicherte Antwort kann nicht als Designstruktur dargestellt werden."));
  }
  const raw = planningDetails("Vollständige Modellantwort", "website-design-draft-raw");
  const code = document.createElement("pre");
  code.textContent = response;
  code.style.whiteSpace = "pre-wrap";
  code.style.overflowWrap = "anywhere";
  raw.append(code);
  draft.append(raw);
  content.append(draft);
  return content;
}
