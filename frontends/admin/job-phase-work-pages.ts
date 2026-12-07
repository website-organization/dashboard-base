import type { JobPhasePage } from "./generated/models/JobPhasePage";
import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import { jobPhaseActionName } from "./job-phase-action-names";

function pageStatus(page: JobPhasePage, phase: JobPipelinePhase | undefined, index: number): JobPhasePage["status"] | "ASSESSING" {
  if (
    index === 0 &&
    phase?.status === "RUNNING" &&
    page.status === "FAILED" &&
    page.ready &&
    page.findings.length > 0 &&
    page.findings.every((finding) => /^[A-Z][A-Z_]+$/u.test(finding))
  )
    return "ASSESSING";
  return page.status;
}

export function jobPhaseWorkPages(pages: JobPhasePage[], phase: JobPipelinePhase | undefined, index: number): HTMLElement {
  const section = document.createElement("section");
  section.className = "job-work-pages";
  const heading = document.createElement("h4");
  heading.textContent = index === 0 ? "Erfassung nach Unterseiten" : "Umsetzung nach Unterseiten";
  section.append(heading);
  const active = phase?.actions.filter((action) => action.status === "RUNNING").at(-1);
  if (active) {
    const current = document.createElement("p");
    current.textContent = `Aktuell: ${jobPhaseActionName(active.name)}`;
    section.append(current);
  }
  if (!pages.length) {
    const empty = document.createElement("p");
    empty.textContent = "Für diesen Durchlauf sind noch keine seitenspezifischen Daten verfügbar.";
    section.append(empty);
    return section;
  }
  const own = pages.filter((page) => page.key !== "shared");
  const completed = own.filter((page) => page.ready).length;
  const failed = own.filter((page) => pageStatus(page, phase, index) === "FAILED").length;
  const assessing = own.filter((page) => pageStatus(page, phase, index) === "ASSESSING").length;
  const summary = document.createElement("p");
  summary.textContent = `${completed} von ${own.length} Unterseiten ${index === 0 ? "erfasst" : "mit Dateistand"} · ${failed} mit Befunden`;
  if (assessing) summary.textContent += ` · ${assessing} mit ausstehender Befundeinordnung`;
  const progress = document.createElement("progress");
  progress.max = Math.max(1, own.length);
  progress.value = completed;
  progress.setAttribute("aria-label", summary.textContent);
  section.append(summary, progress);
  const labels = {
    PENDING: "Ausstehend",
    RUNNING: "In Bearbeitung",
    COMPLETED: index === 0 ? "Erfasst" : "Dateistand vorhanden",
    FAILED: "Mit Befunden",
    UNKNOWN: "Nicht überliefert",
    ASSESSING: "Einordnung ausstehend",
  };
  for (const page of pages) {
    const status = pageStatus(page, phase, index);
    const details = document.createElement("details");
    details.className = "job-work-page";
    details.dataset.panelKey = `work-page-${index}-${page.key}`;
    details.dataset.status = status;
    const title = document.createElement("summary");
    title.textContent = `${page.label} · ${labels[status]}`;
    details.append(title);
    let rendered = false;
    details.addEventListener("toggle", () => {
      if (!details.open || rendered) return;
      rendered = true;
      if (page.original_url && /^https?:\/\//u.test(page.original_url)) {
        const original = document.createElement("p");
        const link = document.createElement("a");
        link.textContent = page.original_url;
        link.href = page.original_url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        original.append("Original: ", link);
        details.append(original);
      }
      if (page.path) {
        const path = document.createElement("p");
        path.textContent = `Seitenpfad: ${page.path}`;
        details.append(path);
      }
      const metrics = document.createElement("dl");
      metrics.className = "job-work-metrics";
      for (const entry of page.details) {
        const name = document.createElement("dt");
        name.textContent = entry.label;
        const value = document.createElement("dd");
        value.textContent = entry.value;
        metrics.append(name, value);
      }
      details.append(metrics);
      for (const finding of page.findings) {
        const message = document.createElement("p");
        message.className = "job-build-reason";
        message.textContent = finding;
        details.append(message);
      }
      const files = document.createElement("details");
      files.dataset.panelKey = `work-page-${index}-${page.key}-files`;
      const label = document.createElement("summary");
      label.textContent = `${index === 0 ? "Originaldateiverweise" : "Zugeordnete Dateien"} · ${page.files.length}`;
      files.append(label);
      let listed = false;
      files.addEventListener("toggle", () => {
        if (!files.open || listed) return;
        listed = true;
        const list = document.createElement("ul");
        list.className = "job-work-files";
        for (const name of page.files) {
          const item = document.createElement("li");
          item.textContent = name;
          list.append(item);
        }
        files.append(list);
      });
      details.append(files);
    });
    section.append(details);
  }
  return section;
}
