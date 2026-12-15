import type { JobPhasePage } from "./generated/models/JobPhasePage";
import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import { jobPhaseActionName } from "./job-phase-action-names";
import type { JobCaptureProgress } from "./generated/models/JobCaptureProgress";
import { jobWorkPage } from "./job-work-page";
import { planningTiming } from "./job-planning-time";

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

export function jobPhaseWorkPages(
  pages: JobPhasePage[],
  phase: JobPipelinePhase | undefined,
  index: number,
  loadPage?: (key: string) => Promise<JobPhasePage>,
  captureProgress?: JobCaptureProgress | null,
): HTMLElement {
  const section = document.createElement("section");
  section.className = "job-work-pages";
  const heading = document.createElement("h4");
  heading.textContent = index === 0 ? "Erfassung nach Unterseiten" : "Umsetzung nach Unterseiten";
  section.append(heading);
  if (index === 0 && phase) {
    const label = document.createElement("p");
    label.textContent = "Gesamte Erfassungsphase";
    const timing = planningTiming(phase.started_at, phase.finished_at, phase.status === "RUNNING");
    section.append(label, timing);
  }
  if (index === 0 && captureProgress) {
    const discovered = document.createElement("p");
    discovered.className = "job-capture-discovered";
    discovered.textContent = `${captureProgress.discovered_urls} URLs gefunden · ${captureProgress.waiting_urls} warten auf das Einlesen`;
    section.append(discovered);
  }
  const active = phase?.actions.filter((action) => action.status === "RUNNING").at(-1);
  if (active) {
    const current = document.createElement("p");
    current.textContent = `Aktuell: ${jobPhaseActionName(active.name)}`;
    section.append(current, planningTiming(active.started_at ?? null, active.finished_at ?? null, phase?.status === "RUNNING"));
  } else if (index === 0 && phase?.status === "RUNNING") {
    const current = document.createElement("p");
    const ownPages = pages.filter((page) => page.key !== "shared");
    const finishing = ownPages.length > 0 && ownPages.every((page) => page.ready);
    current.textContent = finishing
      ? "Aktuell: Erfasste Unterseiten zusammenführen und gemeinsame Erfassung vorbereiten"
      : "Aktuell: Unterseiten, zugehörige Dateien und Browseransichten erfassen";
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
  const counted = index === 0 ? "eingelesenen Unterseiten vollständig erfasst" : "Unterseiten mit Dateistand";
  summary.textContent = `${completed} von ${own.length} ${counted} · ${failed} mit Befunden`;
  if (assessing) summary.textContent += ` · ${assessing} mit ausstehender Befundeinordnung`;
  const progress = document.createElement("progress");
  progress.max = Math.max(1, own.length);
  progress.value = completed;
  progress.setAttribute("aria-label", summary.textContent);
  section.append(summary, progress);
  if (index === 0 && phase?.status === "RUNNING" && own.length > 0 && completed === own.length) {
    const remaining = document.createElement("p");
    remaining.textContent = "Alle Unterseiten sind erfasst. Die gesamte Erfassungsphase läuft weiter; der aktuelle Schritt steht oben.";
    section.append(remaining);
  }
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
    section.append(jobWorkPage(page, index, status, labels[status], loadPage));
  }
  return section;
}
