import type { JobAcceptancePlan } from "./generated/models/JobAcceptancePlan";
import type { JobInspectionPage } from "./generated/models/JobInspectionPage";
import type { JobInspectionResult } from "./generated/models/JobInspectionResult";

const labels = { PENDING: "Ausstehend", RUNNING: "Läuft", PASSED: "Bestanden", FAILED: "Mit Befunden" };

function caseStatus(results: JobInspectionResult[], widths: number[]): keyof typeof labels {
  if (results.some((result) => result.status === "FAILED")) return "FAILED";
  return widths.length > 0 && widths.every((width) => results.some((result) => result.width === width && result.status === "PASSED"))
    ? "PASSED"
    : "PENDING";
}

export function jobInspectionPages(plan: JobAcceptancePlan | null, executions: JobInspectionPage[]): HTMLElement {
  const section = document.createElement("section");
  section.className = "job-inspection-results";
  const title = document.createElement("h4");
  title.textContent = "Ausführung des Prüfplans";
  section.append(title);
  const pages = plan?.pages ?? [];
  if (!pages.length) {
    const empty = document.createElement("p");
    empty.textContent = "Für diese Schleife ist kein seitenspezifischer Prüfplan überliefert.";
    section.append(empty);
    return section;
  }
  const passed = executions.filter((execution) => execution.status === "PASSED").length;
  const summary = document.createElement("p");
  const cases = pages.reduce((sum, page) => sum + page.cases.length, 0);
  summary.textContent = `${passed} von ${pages.length} Seiten vollständig bestanden · ${cases} geplante Prüffälle`;
  const note = document.createElement("p");
  note.textContent = "Einzelne Browserfälle können bestanden sein, obwohl für die Seite noch Befunde oder unvollständige Nachweise vorliegen.";
  const progress = document.createElement("progress");
  progress.max = pages.length;
  progress.value = passed;
  progress.setAttribute("aria-label", `${passed} von ${pages.length} Seiten vollständig bestanden`);
  section.append(summary, progress, note);
  for (const [index, page] of pages.entries()) {
    const execution = executions.find((item) => item.source_page === page.source_page);
    const status = execution?.status ?? "PENDING";
    const details = document.createElement("details");
    details.className = "job-inspection-page";
    details.dataset.panelKey = `inspection-page-${page.source_page}`;
    details.dataset.status = status;
    const heading = document.createElement("summary");
    heading.textContent = `Seite ${index + 1} · ${page.path} · ${labels[status]}`;
    details.append(heading);
    let rendered = false;
    details.addEventListener("toggle", () => {
      if (!details.open || rendered) return;
      rendered = true;
      const original = document.createElement("p");
      original.textContent = `Original: ${page.original_url}`;
      const widths = document.createElement("p");
      widths.textContent = `Geplante Ansichten: ${page.viewports.map((width) => `${width}px`).join(", ")}`;
      details.append(original, widths);
      for (const finding of execution?.findings ?? []) {
        const message = document.createElement("p");
        message.className = "job-build-reason";
        message.textContent = finding;
        details.append(message);
      }
      if (!page.cases.length) {
        const empty = document.createElement("p");
        empty.textContent = "Keine einzelnen Browserfälle im gespeicherten Prüfplan vorhanden.";
        details.append(empty);
      }
      for (const scenario of page.cases) {
        const results = execution?.cases.find((item) => item.id === scenario.id)?.results ?? [];
        const checked = caseStatus(results, page.viewports);
        const entry = document.createElement("details");
        entry.className = "job-inspection-check";
        entry.dataset.panelKey = `inspection-case-${page.source_page}-${scenario.id}`;
        entry.dataset.status = checked;
        const name = document.createElement("summary");
        name.textContent = `${scenario.description} · ${labels[checked]}`;
        const path = document.createElement("p");
        path.textContent = `Prüffall: ${scenario.id} · Seitenpfad: ${scenario.path}`;
        entry.append(name, path);
        for (const width of page.viewports) {
          const result = results.find((item) => item.width === width);
          const line = document.createElement("p");
          const view = `${width < 768 ? "Mobil" : "Desktop"} · ${width}px`;
          line.textContent = result
            ? `${view} · ${labels[result.status]} · ${result.duration_ms ?? "?"} ms · ${result.completed_steps ?? "?"} Schritte ausgeführt`
            : `${view} · Noch kein zugeordnetes Ergebnis`;
          if (result?.error) line.textContent += ` · ${result.error}`;
          if (result?.failed_step != null) line.textContent += ` · Fehler bei Schritt ${result.failed_step + 1}`;
          entry.append(line);
        }
        details.append(entry);
      }
    });
    section.append(details);
  }
  return section;
}
