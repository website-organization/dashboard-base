import type { JobWebsitePlanningStage } from "./generated/models/JobWebsitePlanningStage";
import type { JobWebsitePlanningPage } from "./generated/models/JobWebsitePlanningPage";
import { jobWebsiteMapping, planningDetails, planningText, whenPlanningOpens } from "./job-website-mapping";
import { jobDesignDiagnostics } from "./job-design-diagnostics";
import { jobMappingDiagnostics } from "./job-mapping-diagnostics";

const statuses: Record<string, string> = {
  PENDING: "Noch offen",
  RUNNING: "In Bearbeitung",
  COMPLETED: "Abgearbeitet",
  INCOMPLETE: "Noch unvollständig",
  FAILED: "Fehlgeschlagen",
};

function planAnchor(pageId: string, sectionId: string): string {
  return `website-plan-${encodeURIComponent(pageId)}-${encodeURIComponent(sectionId)}`;
}

function pageFunctions(page: JobWebsitePlanningPage): HTMLElement {
  const planned = page.functions.filter((item) => item.planned).length;
  const details = planningDetails(`${planned}/${page.functions.length} Funktionen eingeplant`, `website-functions-${page.id}`);
  const list = document.createElement("ul");
  for (const item of page.functions) {
    const row = document.createElement("li");
    const entry = planningDetails(`${item.id} · ${item.planned ? "Eingeplant" : "Noch offen"}`, `website-function-${page.id}-${item.id}`);
    entry.append(planningText(item.original));
    if (item.planned && item.section_id) {
      const link = document.createElement("a");
      link.href = `#${planAnchor(page.id, item.section_id)}`;
      link.textContent = `Stelle im Seitenplan: ${item.section_id}`;
      link.addEventListener("click", () => {
        const target = document.getElementById(planAnchor(page.id, item.section_id ?? ""));
        if (target instanceof HTMLDetailsElement) target.open = true;
      });
      entry.append(link);
      if (item.implementation) entry.append(planningText(`Umsetzung: ${item.implementation}`));
      if (item.interaction) entry.append(planningText(`Bedienverhalten: ${item.interaction}`));
      for (const state of item.states) entry.append(planningText(`Zustand: ${state}`));
    }
    row.append(entry);
    list.append(row);
  }
  details.append(list);
  return details;
}

export function jobWebsitePlanning(stage: JobWebsitePlanningStage | undefined, kind: string): HTMLElement {
  const content = document.createElement("section");
  if (!stage) {
    content.textContent = "Für diese Phase sind noch keine Planungsdaten verfügbar.";
    if (kind === "DESIGN")
      for (const label of ["Gesamtwirkung", "Visuelle Hierarchie", "Seitenaufbau und Anzahl der Unterseiten"])
        content.append(planningText(`${label} festgelegt? Noch offen`));
    return content;
  }
  content.append(planningText(`Bearbeitungsstand: ${statuses[stage.status] ?? stage.status}`));
  if (kind === "DESIGN") content.append(jobDesignDiagnostics(stage));
  if (kind === "MAPPING") content.append(jobMappingDiagnostics(stage));
  const mappingComplete = !stage.decisions.some((decision) => decision.label === "Zuordnung abgeschlossen" && decision.value === "Nein");
  if (kind === "DESIGN" && stage.status !== "FAILED" && stage.decisions.length === 0)
    for (const label of ["Gesamtwirkung", "Visuelle Hierarchie", "Seitenaufbau und Anzahl der Unterseiten"])
      content.append(planningText(`${label} festgelegt? Noch offen`));
  for (const decision of stage.decisions) content.append(planningText(`${decision.label}: ${decision.value}`));
  if (kind === "DESIGN")
    content.append(
      planningText(
        stage.pages.length
          ? `${stage.pages.length} Seiten vorgesehen`
          : stage.status === "FAILED"
            ? "Kein freigegebenes Design vorhanden."
            : "Seitenstruktur und Anzahl noch offen",
      ),
    );
  if (kind === "PAGE_PLANS")
    content.append(
      planningText(
        mappingComplete
          ? `Gesamt: ${stage.planned_functions}/${stage.total_functions} Funktionen eingeplant`
          : "Funktionsumfang noch offen; Mapping nicht abgeschlossen.",
      ),
    );
  for (const page of stage.pages) {
    const detail = planningDetails(`${page.title} · ${statuses[page.status] ?? page.status}`, `website-${kind}-${page.id}`);
    detail.append(planningText(page.purpose));
    if (page.path) detail.append(planningText(`Zielseite: ${page.path}`));
    for (const paragraph of page.details) detail.append(planningText(paragraph));
    if (kind === "MAPPING") {
      detail.append(planningText(`${page.elements.length} Originalelemente zugeordnet`));
      whenPlanningOpens(detail, () => {
        detail.append(jobWebsiteMapping(page.elements, page.id));
        const functions = planningDetails(`${page.functions.length} zugeordnete Funktionen`, `website-mapping-functions-${page.id}`);
        whenPlanningOpens(functions, () => {
          for (const item of page.functions) functions.append(planningText(`${item.id}: ${item.original}`));
        });
        detail.append(functions);
      });
    }
    if (kind === "PAGE_PLANS") {
      if (mappingComplete && page.id !== "__global__") detail.append(pageFunctions(page));
      for (const section of page.sections) {
        const area = planningDetails(section.title, `website-plan-section-${page.id}-${section.id}`);
        area.id = planAnchor(page.id, section.id);
        area.append(
          planningText(section.layout),
          planningText(`Desktop: ${section.desktop}`),
          planningText(`Mobil: ${section.mobile}`),
          planningText(`Originalelemente: ${section.element_ids.join(", ") || "Gemeinsame Gestaltung und Komponenten"}`),
        );
        for (const item of page.functions.filter((entry) => entry.planned && entry.section_id === section.id)) {
          area.append(planningText(`${item.id}: ${item.implementation ?? ""}`), planningText(`Bedienverhalten: ${item.interaction ?? ""}`));
          for (const state of item.states) area.append(planningText(`Zustand: ${state}`));
        }
        detail.append(area);
      }
    }
    content.append(detail);
  }
  if (kind === "MAPPING") {
    const discarded = planningDetails(`Verworfene Originalelemente und Medien (${stage.discarded.length})`, "website-discarded");
    whenPlanningOpens(discarded, () => discarded.append(jobWebsiteMapping(stage.discarded, "discarded")));
    content.append(discarded);
  }
  for (const finding of stage.findings) content.append(planningText(finding));
  return content;
}
